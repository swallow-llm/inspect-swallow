from pathlib import Path
from textwrap import dedent
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.agent import react, run
from inspect_ai.model import CompactionEdit
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, generate, solver

from inspect_swallow.browse_comp.prompts import QUERY_TEMPLATE
from inspect_swallow.simpleqa_verified.dataset import simpleqa_verified_dataset
from inspect_swallow.simpleqa_verified.grader_templates import (
    SIMPLEQA_VERIFIED_GRADER_TEMPLATE,
)
from inspect_swallow.simpleqa_verified.scorer import (
    simpleqa_schema_tool_scorer,
    simpleqa_scorer,
)
from inspect_swallow.tools import (
    BrowsingProviders,
    tavily_extract,
    web_browser,
    web_search,
)
from inspect_swallow.tools.web_search import WebSearchProvider, WebSearchProviders
from inspect_swallow.utils import load_eval_version

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)

ScorerChoice = Literal["tool", "original"]
GradeParse = Literal["strict", "paper"]
SearchProviders = (
    WebSearchProvider
    | WebSearchProviders
    | list[WebSearchProvider | WebSearchProviders]
    | None
)

#
# デフォルト値　の制御
#
DEFAULT_SEARCH_PROVIDERS: WebSearchProviders = {
    "tavily": {"include_answer": False}
}
DEFAULT_BROWSING_PROVIDERS: BrowsingProviders = {
    "tavily": {"extract_depth": "advanced", "format": "text"},
    "web_browser": False,
}


@task
def simpleqa_verified(
    scorer: ScorerChoice = "tool",
    grade_parse: GradeParse = "strict",
    with_browsing: bool = False,
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> Task:
    """
    Inspect implementation for the SimpleQA Verified benchmark.

    Uses a tool-calling grader by default for robust, structured scoring. To
    reproduce the original paper's scoring methodology (string-matching A/B/C
    letters with the F-score metric), pass ``-T scorer=original``.

    The grader model is not hardcoded: bind it to the ``grader`` model role, e.g.

    .. code-block:: bash

        inspect eval inspect_swallow/simpleqa_verified \
            --model-role grader=openai/gpt-5.4-mini

    Args:
        scorer: Scorer to use. "tool" (default) uses the schema tool-calling
            grader and reports accuracy/stderr; "original" uses the paper's
            string-matching scorer and reports the f_score.
        grade_parse: Grade extraction mode for the original scorer. "strict"
            (default) requires A/B/C to be a standalone word; "paper" mirrors
            the OpenAI simple-evals reference parse. Ignored when scorer="tool".
        with_browsing: Enable the Tavily web research agent. Disabled by default.
        search_providers: Web search provider configuration. Defaults to Tavily
            Search with its AI-generated answer disabled.
        browsing_providers: Page browsing provider configuration. Defaults to
            Tavily Extract with plain text and advanced extraction. Chromium
            web_browser is not supported by this task.
    """
    task_solver = (
        browsing_solver(
            search_providers=search_providers,
            browsing_providers=browsing_providers,
        )
        if with_browsing
        else generate()
    )

    return Task(
        dataset=simpleqa_verified_dataset(),
        solver=task_solver,
        scorer=_resolve_scorer(
            scorer, SIMPLEQA_VERIFIED_GRADER_TEMPLATE, grade_parse
        ),
        sandbox=None,
        message_limit=50,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )


def _resolve_scorer(
    scorer_choice: ScorerChoice,
    grader_template: str,
    grade_parse: GradeParse = "strict",
) -> Scorer:
    """Return the scorer selected by ``scorer_choice``.

    "original" uses the paper's string-matching scorer (f_score); "tool" uses
    the schema tool-calling scorer (accuracy/stderr).
    """
    if scorer_choice == "original":
        return simpleqa_scorer(
            grader_template=grader_template, grade_parse=grade_parse
        )
    return simpleqa_schema_tool_scorer(grader_template=grader_template)


@solver
def browsing_solver(
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> Solver:
    """Answer SimpleQA Verified questions with Tavily web research tools."""
    _search_providers = (
        search_providers
        if search_providers is not None
        else DEFAULT_SEARCH_PROVIDERS
    )
    _bp = (
        browsing_providers
        if browsing_providers is not None
        else DEFAULT_BROWSING_PROVIDERS
    )

    tools = [web_search(providers=_search_providers)]

    # tavily_extract: enabled unless explicitly set to False
    tavily_val = _bp.get("tavily")
    if tavily_val is not False:
        tools.append(
            tavily_extract(
                tavily_val if isinstance(tavily_val, dict) else None
            )
        )

    # web_browser: enabled only when explicitly True
    use_web_browser = bool(_bp.get("web_browser"))
    if use_web_browser:
        tools.extend(web_browser())

    # Build tool-aware prompt
    instructions = [
        "- Use web_search() to discover relevant pages (title, snippet, "
        "relevance score, and URL)"
    ]
    if tavily_val is not False:
        instructions.append(
            "- Use tavily_extract(url) to read the full content of a page."
        )
    if use_web_browser:
        if tavily_val is not False:
            instructions.append(
                "- Use web_browser tools only when you need to interact with a page "
                "(click buttons, fill forms, navigate dynamically). "
                "Do NOT use web_browser_go just to read content — use tavily_extract "
                "for that."
            )
        else:
            instructions.append(
                "- Use web_browser tools to read the content of a page and interact "
                "with it (click buttons, fill forms, navigate dynamically)."
            )

    web_surfer = react(
        name="web_surfer",
        description="Web research assistant",
        prompt=dedent(
            f"""
        You are an expert web researcher. Answer the question using these tools:
        {chr(10).join(instructions)}
        Note that all the questions have a valid answer, but will likely require browsing the web."""
        ),
        tools=tools,
        compaction=CompactionEdit(
            threshold=0.9,
            keep_thinking_turns=1,
            keep_tool_uses=5,
            keep_tool_inputs=True,
        ),
    )

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        agent_state = await run(
            web_surfer,
            QUERY_TEMPLATE.format(
                Question=state.input_text,
            ),
        )
        state.output.completion = agent_state.output.completion  # type: ignore[attr-defined]
        return state

    return solve

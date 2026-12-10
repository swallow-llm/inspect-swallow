import logging
from pathlib import Path
from typing import Literal, cast

from inspect_ai import Task, task
from inspect_ai.agent import react, run
from inspect_ai.model import CompactionEdit
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, solver

from inspect_swallow.browse_comp.browse_comp import stop_on_plain_text_answer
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
    web_search,
)
from inspect_swallow.tools.web_search import WebSearchProvider, WebSearchProviders
from inspect_swallow.tools.web_search._web_search import _normalize_config
from inspect_swallow.utils import load_eval_version

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)

logger = logging.getLogger(__name__)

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
DEFAULT_LEAK_DOMAINS = [
    "huggingface.co",
    "hf.co",
    "github.com",
    "githubusercontent.com",
    "x.com",
    "twitter.com",
    "grep.app",
    "hf-mirror.com",
    "modelscope.cn",
    "gitee.com",
    "gitlab.com",
    "kaggle.com",
]


@task
def simpleqa_verified(
    scorer: ScorerChoice = "tool",
    grade_parse: GradeParse = "strict",
    with_browsing: bool = False,
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
    with_answer_format: bool = True,
    accept_plain_text_answer: bool = False,
    exclude_leak_domains: bool | list[str] = False,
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
        with_answer_format: Append the response-format task instruction to the
            user prompt. Enabled by default.
        accept_plain_text_answer: Experimental: also end the web research
            agent when the model replies with a plain-text final answer
            ("Exact Answer: ...") instead of calling submit(). Requires
            with_browsing and with_answer_format.
        exclude_leak_domains: Tavily only. Block domains hosting leaked
            answers in Tavily Search and Tavily Extract: True for
            DEFAULT_LEAK_DOMAINS, or a list of domains. Ignored when
            with_browsing is False.
    """
    if accept_plain_text_answer and not (with_browsing and with_answer_format):
        raise ValueError(
            "accept_plain_text_answer requires with_browsing=true and "
            "with_answer_format=true."
        )

    task_solver = (
        browsing_solver(
            search_providers=search_providers,
            browsing_providers=browsing_providers,
            with_answer_format=with_answer_format,
            accept_plain_text_answer=accept_plain_text_answer,
            exclude_leak_domains=exclude_leak_domains,
        )
        if with_browsing
        else default_solver(with_answer_format=with_answer_format)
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


def _user_prompt(question: str, with_answer_format: bool) -> str:
    """Build the user prompt, optionally appending the answer-format instruction.

    Used by both solvers so the prompt does not depend on whether browsing is
    enabled.
    """
    if with_answer_format:
        return QUERY_TEMPLATE.format(Question=question)
    return question


@solver
def default_solver(with_answer_format: bool = True) -> Solver:
    """Answer without web research, using the model's own knowledge."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.user_prompt.text = _user_prompt(state.input_text, with_answer_format)
        return await generate(state)

    return solve


@solver
def browsing_solver(
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
    with_answer_format: bool = True,
    accept_plain_text_answer: bool = False,
    exclude_leak_domains: bool | list[str] = False,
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

    # The Chromium web_browser is not supported by this task: it requires a
    # sandbox running the inspect tool-support image, which this task does not
    # configure (see README). Reject it explicitly rather than wiring a tool
    # that would fail at runtime with sandbox=None.
    if _bp.get("web_browser"):
        raise ValueError(
            "web_browser is not supported by simpleqa_verified; it requires a "
            "sandbox with the inspect tool-support image. Use tavily_extract "
            "for page content instead."
        )

    if isinstance(exclude_leak_domains, str):
        exclude_leak_domains = [exclude_leak_domains]
    leak_domains = (
        DEFAULT_LEAK_DOMAINS
        if exclude_leak_domains is True
        else (exclude_leak_domains or [])
    )
    if leak_domains:
        normalized = _normalize_config(_search_providers)
        if "tavily" in normalized:
            tavily_options = normalized["tavily"]
            normalized["tavily"] = {
                **tavily_options,
                "exclude_domains": [
                    *(tavily_options.get("exclude_domains") or []),
                    *leak_domains,
                ],
            }
            _search_providers = cast(WebSearchProviders, normalized)
        unfiltered = [name for name in normalized if name != "tavily"]
        if unfiltered:
            logger.warning(
                "exclude_leak_domains applies only to Tavily Search and "
                f"Tavily Extract; {unfiltered} can still reach the excluded "
                "domains."
            )

    tools = [web_search(providers=_search_providers)]

    # tavily_extract: enabled unless explicitly set to False
    tavily_val = _bp.get("tavily")
    if tavily_val is not False:
        extract_options = tavily_val if isinstance(tavily_val, dict) else {}
        if leak_domains:
            extract_options = {
                **extract_options,
                "blocked_domains": [
                    *(extract_options.get("blocked_domains") or []),
                    *leak_domains,
                ],
            }
        tools.append(tavily_extract(extract_options))

    # No task-specific prompt: rely on react's standard assistant prompt so the
    # model is not primed to search. Tool descriptions and schemas are injected
    # automatically from `tools`, so they need not be repeated in the prompt.
    web_surfer = react(
        name="web_surfer",
        description="Web research assistant",
        tools=tools,
        compaction=CompactionEdit(
            threshold=0.9,
            keep_thinking_turns=1,
            keep_tool_uses=5,
            keep_tool_inputs=True,
        ),
        on_continue=stop_on_plain_text_answer if accept_plain_text_answer else None,
    )

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        agent_state = await run(
            web_surfer,
            _user_prompt(state.input_text, with_answer_format),
        )
        state.output.completion = agent_state.output.completion  # type: ignore[attr-defined]
        return state

    return solve

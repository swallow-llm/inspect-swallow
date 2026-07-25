from pathlib import Path
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.agent import AgentPrompt, AgentSubmit, react, run
from inspect_ai.model import CompactionEdit, GenerateConfig, get_model
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, generate, solver
from inspect_ai.tool import Tool, ToolResult, tool, tool_with

from inspect_swallow.japanese_simpleqa.dataset import japanese_simpleqa_dataset
from inspect_swallow.japanese_simpleqa.grader_templates import (
    JAPANESE_SIMPLEQA_GRADER_TEMPLATE,
)
from inspect_swallow.japanese_simpleqa.prompts import (
    ASSISTANT_PROMPT,
    CONTINUE_PROMPT,
    QUERY_TEMPLATE,
    REACT_PROMPT,
    SUBMIT_PROMPT,
)
from inspect_swallow.japanese_simpleqa.scorer import (
    simpleqa_schema_tool_scorer,
    simpleqa_scorer,
)
from inspect_swallow.tools import (
    BrowsingProviders,
    tavily_extract,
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
DEFAULT_GRADER_MODEL = "openai/gpt-5.4-mini"
DEFAULT_GRADER_REASONING_EFFORT = "medium"
WEB_SEARCH_DESCRIPTION = (
    "Web検索ツール。短く焦点を絞ったクエリを使い、"
    "関連するページのタイトル、スニペット、関連度スコア、URLを取得します。"
)
WEB_SEARCH_PARAMETERS = {
    "query": (
        "検索クエリ。特定の名前や語句を完全一致させる場合は、"
        "ダブルクォートで囲んでください。"
    )
}
TAVILY_EXTRACT_DESCRIPTION = (
    "Tavily Extract APIを使ってWebページの内容を取得するツール。"
    "web_searchで返されたURL、または既知のURLの本文を読むために使います。"
)
TAVILY_EXTRACT_PARAMETERS = {"url": "内容を抽出するWebページのURL。"}


@tool(name="submit")
def submit_answer() -> Tool:
    async def execute(answer: str) -> ToolResult:
        """評価のために回答を提出します。

        Args:
            answer (str): 提出する回答。
        """
        return answer

    return execute


@task
def japanese_simpleqa(
    scorer: ScorerChoice = "tool",
    grade_parse: GradeParse = "strict",
    with_browsing: bool = False,
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> Task:
    """
    Inspect implementation for the Japanese SimpleQA benchmark.

    Uses a tool-calling grader by default for robust, structured scoring. To
    reproduce the original paper's scoring methodology (string-matching A/B/C
    letters with the F-score metric), pass ``-T scorer=original``.

    The grader model defaults to ``openai/gpt-5.4-mini`` with medium reasoning
    effort, and can be overridden by binding the ``grader`` model role, e.g.

    .. code-block:: bash

        inspect eval inspect_swallow/japanese_simpleqa \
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
        dataset=japanese_simpleqa_dataset(),
        solver=task_solver,
        scorer=_resolve_scorer(
            scorer, JAPANESE_SIMPLEQA_GRADER_TEMPLATE, grade_parse
        ),
        sandbox=None,
        message_limit=50,
        model_roles={
            "grader": get_model(
                DEFAULT_GRADER_MODEL,
                config=GenerateConfig(
                    reasoning_effort=DEFAULT_GRADER_REASONING_EFFORT
                ),
            )
        },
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
    """Answer Japanese SimpleQA questions with Tavily web research tools."""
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
            "web_browser is not supported by japanese_simpleqa; it requires a "
            "sandbox with the inspect tool-support image. Use tavily_extract "
            "for page content instead."
        )

    tools = [
        tool_with(
            web_search(providers=_search_providers),
            description=WEB_SEARCH_DESCRIPTION,
            parameters=WEB_SEARCH_PARAMETERS,
        )
    ]

    instructions = [
        "- web_search() を使って関連するページを見つけます"
        "（タイトル、スニペット、関連度スコア、URL）。"
    ]

    # tavily_extract: enabled unless explicitly set to False
    tavily_val = _bp.get("tavily")
    if tavily_val is not False:
        tools.append(
            tool_with(
                tavily_extract(
                    tavily_val if isinstance(tavily_val, dict) else None
                ),
                description=TAVILY_EXTRACT_DESCRIPTION,
                parameters=TAVILY_EXTRACT_PARAMETERS,
            )
        )
        instructions.append(
            "- tavily_extract(url) を使ってページの全文を読みます。"
        )

    web_surfer = react(
        name="web_surfer",
        description="Web調査アシスタント",
        prompt=AgentPrompt(
            instructions=REACT_PROMPT.format(
                tool_instructions="\n".join(instructions)
            ),
            handoff_prompt=None,
            assistant_prompt=ASSISTANT_PROMPT,
            submit_prompt=SUBMIT_PROMPT,
        ),
        tools=tools,
        submit=AgentSubmit(tool=submit_answer()),
        on_continue=CONTINUE_PROMPT,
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

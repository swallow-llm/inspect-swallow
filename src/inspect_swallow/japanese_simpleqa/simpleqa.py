import re
import logging
from pathlib import Path
from typing import Literal, cast

from inspect_ai import Task, task
from inspect_ai.agent import AgentPrompt, AgentState, AgentSubmit, react, run
from inspect_ai.model import CompactionEdit
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.tool import Tool, ToolResult, tool, tool_with

from inspect_swallow.japanese_simpleqa.dataset import japanese_simpleqa_dataset
from inspect_swallow.japanese_simpleqa.grader_templates import (
    JAPANESE_SIMPLEQA_GRADER_TEMPLATE,
)
from inspect_swallow.japanese_simpleqa.japanese_prompts import (
    ASSISTANT_PROMPT,
    CONTINUE_PROMPT,
    QUERY_TEMPLATE,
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
WEB_SEARCH_DESCRIPTION = (
    "web_search ツールを使ってWebを検索します。クエリは短く焦点を絞り"
    "（400文字未満）、キーワードの羅列ではなく自然言語のフレーズまたは"
    "疑問文として記述してください。複雑なトピックについては、焦点を絞った"
    "個別のクエリでこのツールを複数回呼び出してください。"
)
WEB_SEARCH_PARAMETERS = {
    "query": (
        "検索クエリ。名前や語句を完全一致で検索する場合は、"
        'ダブルクォートで囲んでください（例: \'"John Smith" CEO Acme Corp\'）。'
    )
}
TAVILY_EXTRACT_DESCRIPTION = (
    "Webページの全文を取得・抽出します。"
    "web_searchが返したURL、または既知のURLの内容を読むために使用します。"
    "所定の形式でページの内容を返します。"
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
    with_answer_format: bool = True,
    accept_plain_text_answer: bool = False,
    exclude_leak_domains: bool | list[str] = False,
) -> Task:
    """
    Inspect implementation for the Japanese SimpleQA benchmark.

    Uses a tool-calling grader by default for robust, structured scoring. To
    reproduce the SimpleQA paper's scoring methodology (string-matching A/B/C
    letters), pass ``-T scorer=original``.

    The grader model is not hardcoded: bind it to the ``grader`` model role, e.g.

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
        with_browsing: Enable the web research agent. Disabled by default.
        search_providers: Web search provider configuration. Defaults to Tavily
            Search.
        browsing_providers: Page browsing provider configuration. Defaults to
            Tavily Extract. Chromium web_browser is not supported by this task.
        with_answer_format: Append the response-format task instruction to the
            user prompt. Enabled by default.
        accept_plain_text_answer: Experimental: also end the web research
            agent when the model replies with a plain-text final answer
            ("最終回答: ...") instead of calling submit(). Requires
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
        dataset=japanese_simpleqa_dataset(),
        solver=task_solver,
        scorer=_resolve_scorer(
            scorer, JAPANESE_SIMPLEQA_GRADER_TEMPLATE, grade_parse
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
    """Answer Japanese SimpleQA questions with web research tools."""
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

    # The Chromium web_browser is not supported by this task.
    if _bp.get("web_browser"):
        raise ValueError(
            "web_browser is not supported by japanese_simpleqa; it requires a "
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

    tools = [
        tool_with(
            web_search(providers=_search_providers),
            description=WEB_SEARCH_DESCRIPTION,
            parameters=WEB_SEARCH_PARAMETERS,
        )
    ]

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
        tools.append(
            tool_with(
                tavily_extract(extract_options),
                description=TAVILY_EXTRACT_DESCRIPTION,
                parameters=TAVILY_EXTRACT_PARAMETERS,
            )
        )

    # ReAct agent with Japanese prompts and the submit tool.
    web_surfer = react(
        name="web_surfer",
        description="Web調査アシスタント",
        prompt=AgentPrompt(
            instructions=None,
            handoff_prompt=None,
            assistant_prompt=ASSISTANT_PROMPT,
            submit_prompt=SUBMIT_PROMPT,
        ),
        tools=tools,
        submit=AgentSubmit(tool=submit_answer()),
        on_continue=(
            stop_on_plain_text_answer if accept_plain_text_answer else CONTINUE_PROMPT
        ),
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
            _user_prompt(state.input_text, with_answer_format),
        )
        state.output.completion = agent_state.output.completion  # type: ignore[attr-defined]
        return state

    return solve


async def stop_on_plain_text_answer(state: AgentState) -> bool | str:
    """Experimental: terminate the agent loop when the model answers in plain text (e.g., "最終回答: ...") instead of calling submit().

    Otherwise behaves like on_continue=CONTINUE_PROMPT.
    """
    message = state.output.message
    if message.tool_calls:
        return True
    if re.search(r"最終回答\s*[:：]", message.text):
        return False
    return CONTINUE_PROMPT

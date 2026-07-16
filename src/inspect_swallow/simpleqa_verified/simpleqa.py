from pathlib import Path
from textwrap import dedent
from typing import Any, Literal

from inspect_ai import Task, task
from inspect_ai.agent import react, run
from inspect_ai.model import CompactionEdit, GenerateConfig, Model
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, generate, solver
from inspect_ai.tool import Tool

from inspect_swallow.simpleqa_verified.dataset import simpleqa_verified_dataset
from inspect_swallow.simpleqa_verified.grader_templates import (
    SIMPLEQA_VERIFIED_GRADER_TEMPLATE,
)
from inspect_swallow.simpleqa_verified.scorer import (
    simpleqa_schema_tool_scorer,
    simpleqa_scorer,
)
from inspect_swallow.tools import BrowsingProviders, tavily_extract, web_search
from inspect_swallow.tools.web_search import WebSearchProvider, WebSearchProviders
from inspect_swallow.utils import load_eval_version

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)

ScorerChoice = Literal["tool", "original"]
ScorerModel = str | Model | dict[str, dict[str, Any]] | None
ConfiguredSearchProviders = (
    WebSearchProvider
    | WebSearchProviders
    | list[WebSearchProvider | WebSearchProviders]
)
SearchProviders = ConfiguredSearchProviders | None

DEFAULT_SEARCH_PROVIDERS: WebSearchProviders = {
    "tavily": {"include_answer": False}
}
DEFAULT_BROWSING_PROVIDERS: BrowsingProviders = {
    "tavily": {"extract_depth": "advanced", "format": "text"},
    "web_browser": False,
}
DEFAULT_SCORER_MODEL = "openai/gpt-5.4-mini"
DEFAULT_SCORER_CONFIG = {"reasoning_effort": "medium"}

WEB_RESEARCH_PROMPT = """
You are an expert web researcher answering short factual questions.

{tool_instructions}

Research the answer carefully and use multiple sources when useful. After completing
your research, provide a concise, direct answer to the question. Do not include a
confidence score or a long explanation in the final answer.
""".strip()


@task
def simpleqa_verified(
    scorer: ScorerChoice = "tool",
    scorer_model: ScorerModel = None,
    with_browsing: bool = False,
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> Task:
    """
    Inspect implementation for the SimpleQA Verified benchmark.

    Uses a tool-calling grader by default for robust, structured scoring.
    To reproduce the original paper's scoring methodology, pass
    ``-T scorer=original``.

    The default grader is GPT-5.4-mini with medium reasoning effort. It can be
    overridden with ``scorer_model``:

    .. code-block:: bash

        inspect eval inspect_swallow/simpleqa_verified \
            -T 'scorer_model={"openai/gpt-5.4-mini": {"reasoning_effort": "medium"}}'

    Args:
        scorer: Scorer to use. "tool" (default) uses schema_tool_graded_scorer;
            "original" uses the paper's string-matching scorer.
        scorer_model: Grader model, optionally paired with GenerateConfig values.
            Defaults to GPT-5.4-mini with medium reasoning effort.
        with_browsing: Enable the Tavily web research agent. Disabled by default.
        search_providers: Web search provider configuration. Defaults to Tavily
            Search with its AI-generated answer disabled.
        browsing_providers: Page browsing provider configuration. Defaults to
            Tavily Extract with plain text and advanced extraction. Chromium
            web_browser is not supported by this task.
    """
    resolved_scorer_model, scorer_config = _resolve_scorer_model(scorer_model)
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
            scorer,
            SIMPLEQA_VERIFIED_GRADER_TEMPLATE,
            model=resolved_scorer_model,
            config=scorer_config,
        ),
        sandbox=None,
        message_limit=50,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )


def _web_tools(
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> list[Tool]:
    """Build the Tavily-only tool set used by the web research agent."""
    resolved_search_providers = (
        search_providers
        if search_providers is not None
        else DEFAULT_SEARCH_PROVIDERS
    )
    _validate_tavily_search(resolved_search_providers)
    resolved_browsing_providers: BrowsingProviders = {
        **DEFAULT_BROWSING_PROVIDERS,
        **(browsing_providers or {}),
    }

    if resolved_browsing_providers.get("web_browser"):
        raise ValueError(
            "simpleqa_verified does not support Chromium web_browser; "
            "use Tavily Extract or disable page browsing."
        )

    tools = [web_search(providers=resolved_search_providers)]
    tavily_options = resolved_browsing_providers.get("tavily")
    if tavily_options is not False:
        tools.append(
            tavily_extract(
                tavily_options if isinstance(tavily_options, dict) else None
            )
        )
    return tools


def _validate_tavily_search(
    search_providers: ConfiguredSearchProviders,
) -> None:
    """Reject built-in search and require an enabled Tavily provider."""
    entries = (
        search_providers
        if isinstance(search_providers, list)
        else [search_providers]
    )
    tavily_enabled = False
    for entry in entries:
        if isinstance(entry, str):
            if entry != "tavily":
                raise ValueError(
                    "simpleqa_verified supports only the Tavily search provider."
                )
            tavily_enabled = True
            continue

        unsupported = set(entry) - {"tavily"}
        if unsupported:
            names = ", ".join(sorted(unsupported))
            raise ValueError(
                "simpleqa_verified supports only the Tavily search provider; "
                f"received: {names}."
            )
        if "tavily" in entry and entry["tavily"] is not False:
            tavily_enabled = True

    if not tavily_enabled:
        raise ValueError("Tavily search must be enabled when with_browsing=True.")


@solver
def browsing_solver(
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
) -> Solver:
    """Answer SimpleQA Verified questions with Tavily web research tools."""
    tools = _web_tools(
        search_providers=search_providers,
        browsing_providers=browsing_providers,
    )
    has_extract = len(tools) > 1
    instructions = [
        "- Use web_search to find relevant pages. Keep queries short and focused."
    ]
    if has_extract:
        instructions.append(
            "- Use tavily_extract to read a search result when its snippet is not "
            "enough to establish the answer."
        )

    web_researcher = react(
        name="simpleqa_web_researcher",
        description="Researches short factual questions on the web",
        prompt=dedent(
            WEB_RESEARCH_PROMPT.format(
                tool_instructions="\n".join(instructions),
            )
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
        agent_state = await run(web_researcher, state.input_text)
        state.output.completion = agent_state.output.completion  # type: ignore[attr-defined]
        return state

    return solve


def _resolve_scorer_model(
    scorer_model: ScorerModel,
) -> tuple[str | Model, GenerateConfig]:
    """Resolve a grader model and its generation configuration lazily."""
    if scorer_model is None:
        return DEFAULT_SCORER_MODEL, GenerateConfig(**DEFAULT_SCORER_CONFIG)
    if isinstance(scorer_model, dict):
        if len(scorer_model) != 1:
            raise ValueError("scorer_model must contain exactly one model entry")
        model_name, config = next(iter(scorer_model.items()))
        return model_name, GenerateConfig(**config)
    if isinstance(scorer_model, str):
        return scorer_model, GenerateConfig()
    return scorer_model, GenerateConfig()


def _resolve_scorer(
    scorer_choice: ScorerChoice,
    grader_template: str,
    model: str | Model,
    config: GenerateConfig,
) -> Scorer:
    """Return the appropriate scorer based on the scorer choice.

    Args:
        scorer_choice: "tool" for schema_tool_graded_scorer (default),
            "original" for the paper's string-matching scorer.
        grader_template: The grader template to use.
        model: Grader model.
        config: Grader generation configuration.
    """
    if scorer_choice == "original":
        return simpleqa_scorer(
            grader_template=grader_template,
            model=model,
            model_role=None,
            config=config,
        )
    return simpleqa_schema_tool_scorer(
        grader_template=grader_template,
        model=model,
        model_role=None,
        config=config,
    )

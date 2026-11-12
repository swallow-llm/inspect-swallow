"""
BrowseComp: A Simple Yet Challenging Benchmark for Browsing Agents.

Jason Wei, Zhiqing Sun, et al.
https://arxiv.org/pdf/2504.12516
"""

import logging
import re
from pathlib import Path
from textwrap import dedent
from typing import Any, cast

import numpy as np
from inspect_ai import Task, task
from inspect_ai import model as inspect_model
from inspect_ai.agent import AgentState, react, run
from inspect_ai.model import GenerateConfig, CompactionEdit
from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Metric,
    SampleScore,
    Score,
    Scorer,
    Target,
    metric,
    scorer,
    value_to_float,
)
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_swallow.tools import BrowsingProviders, tavily_extract, web_browser, web_search
from inspect_swallow.tools.web_search import WebSearchProvider, WebSearchProviders
from inspect_swallow.tools.web_search._web_search import _normalize_config
from inspect_ai.util import SandboxEnvironmentType, download

from inspect_swallow.browse_comp.prompts import GRADER_TEMPLATE, QUERY_TEMPLATE
from inspect_swallow.browse_comp.utils import record_to_sample
from inspect_swallow.constants import INSPECT_SWALLOW_CACHE_PATH
from inspect_swallow.utils import load_csv_dataset, load_eval_version, mean_of

BROWSE_COMP_DATASET_URL = (
    "https://openaipublic.blob.core.windows.net/simple-evals/browse_comp_test_set.csv"
)
# SHA256 of browse_comp_test_set.csv, computed 2026-04-07
BROWSE_COMP_DATASET_SHA256 = (
    "7b24471cd5b3eb2a46830a14802b5c029ea62f488ff75a0f88af7923d1454abf"
)
BROWSE_COMP_CACHE_PATH = (
    INSPECT_SWALLOW_CACHE_PATH / "browse_comp" / "browse_comp_test_set.csv"
)

TASK_DIR = Path(__file__).parent
COMPOSE_FILE = TASK_DIR / "compose.yaml"

DEFAULT_DOCKER_SANDBOX = ("docker", str(COMPOSE_FILE))

# Sentinel to distinguish "user did not pass sandbox" from "user passed None"
_SANDBOX_UNSET: object = object()

EVAL_VERSION = load_eval_version(TASK_DIR)

logger = logging.getLogger(__name__)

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

SearchProviders = (
    WebSearchProvider | WebSearchProviders | list[WebSearchProvider | WebSearchProviders] | None
)

ScorerModel = str | inspect_model.Model | dict[str, dict[str, Any]] | None


@task
def browse_comp(
    with_browsing: bool = False,
    num_samples: int | None = None,
    scorer_model: ScorerModel = None,
    sandbox: SandboxEnvironmentType | None = _SANDBOX_UNSET,  # type: ignore[assignment]
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
    accept_plain_text_answer: bool = False,
    exclude_leak_domains: bool | list[str] = False,
) -> Task:
    scorer_model, scorer_config = _resolve_scorer_model(scorer_model)

    if with_browsing:
        _solver = browsing_solver(
            search_providers=search_providers,
            browsing_providers=browsing_providers,
            accept_plain_text_answer=accept_plain_text_answer,
            exclude_leak_domains=exclude_leak_domains,
        )
    else:
        _solver = basic_solver()

    # Auto-determine sandbox: only needed when web_browser is enabled
    _bp = browsing_providers if browsing_providers is not None else DEFAULT_BROWSING_PROVIDERS
    if sandbox is _SANDBOX_UNSET:
        _sandbox: SandboxEnvironmentType | None = (
            DEFAULT_DOCKER_SANDBOX if (with_browsing and _bp.get("web_browser")) else None
        )
    else:
        _sandbox = sandbox  # type: ignore[assignment]

    download(
        BROWSE_COMP_DATASET_URL, BROWSE_COMP_DATASET_SHA256, BROWSE_COMP_CACHE_PATH
    )
    return Task(
        dataset=load_csv_dataset(
            str(BROWSE_COMP_CACHE_PATH),
            eval_name="browse_comp",
            sample_fields=record_to_sample,
            limit=num_samples,
        ),
        solver=_solver,
        scorer=browse_comp_scorer(scorer_model, scorer_config),
        sandbox=_sandbox,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )

def _resolve_scorer_model(
    scorer_model: ScorerModel,
) -> tuple[inspect_model.Model, GenerateConfig]:
    if isinstance(scorer_model, dict):
        model_name, config_kwargs = next(iter(scorer_model.items()))
        return inspect_model.get_model(model_name), GenerateConfig(**config_kwargs)
    if isinstance(scorer_model, str):
        return inspect_model.get_model(scorer_model), GenerateConfig()
    if scorer_model is None:
        return inspect_model.get_model(), GenerateConfig()
    return scorer_model, GenerateConfig()


DEFAULT_SEARCH_PROVIDERS: list[WebSearchProvider | WebSearchProviders] = [
    "openai",
    {"tavily": {"include_answer": False}}
]

DEFAULT_BROWSING_PROVIDERS: BrowsingProviders = {"tavily": {"extract_depth": "advanced", "format": "text"}, "web_browser": False}

@solver
def browsing_solver(
    search_providers: SearchProviders = None,
    browsing_providers: BrowsingProviders | None = None,
    accept_plain_text_answer: bool = False,
    exclude_leak_domains: bool | list[str] = False,
) -> Solver:
    """Web-browsing agent for browse_comp.

    Uses tavily_extract to fetch page content and web_search to discover relevant pages (title, snippet, and URL).
    Optionally enables web_browser tools for interactive pages (requires Docker sandbox).
    If accept_plain_text_answer is True (experimental), the agent also terminates when the model replies with
    a final answer ("Exact Answer: ...") as plain text instead of calling submit().
    exclude_leak_domains removes the given domains (True: DEFAULT_LEAK_DOMAINS) from Tavily Search and Tavily Extract.
    """
    _search_providers = search_providers if search_providers is not None else DEFAULT_SEARCH_PROVIDERS
    _bp = browsing_providers if browsing_providers is not None else DEFAULT_BROWSING_PROVIDERS

    if isinstance(exclude_leak_domains, str):
        exclude_leak_domains = [exclude_leak_domains]
    leak_domains = DEFAULT_LEAK_DOMAINS if exclude_leak_domains is True else (exclude_leak_domains or [])
    if leak_domains:
        normalized = _normalize_config(_search_providers)
        if "tavily" in normalized:
            tavily_options = normalized["tavily"]
            normalized["tavily"] = {
                **tavily_options,
                "exclude_domains": [*(tavily_options.get("exclude_domains") or []), *leak_domains],
            }
            _search_providers = cast(WebSearchProviders, normalized)
        unfiltered = [name for name in normalized if name != "tavily"] + (["web_browser"] if _bp.get("web_browser") else [])
        if unfiltered:
            logger.warning(
                "exclude_leak_domains applies only to Tavily Search and Tavily Extract; "
                f"{unfiltered} can still reach the excluded domains."
            )

    tools = [web_search(providers=_search_providers)]

    # tavily_extract: enabled unless explicitly set to False
    tavily_val = _bp.get("tavily")
    if tavily_val is not False:
        extract_options = tavily_val if isinstance(tavily_val, dict) else {}
        if leak_domains:
            extract_options = {
                **extract_options,
                "blocked_domains": [*(extract_options.get("blocked_domains") or []), *leak_domains],
            }
        tools.append(tavily_extract(extract_options))

    # web_browser: enabled only when explicitly True
    use_web_browser = bool(_bp.get("web_browser"))
    if use_web_browser:
        tools.extend(web_browser())

    # Build tool-aware prompt
    instructions = ["- Use web_search() to discover relevant pages (title, snippet, relevance score, and URL)"]
    if tavily_val is not False:
        instructions.append("- Use tavily_extract(url) to read the full content of a page.")
    if use_web_browser:
        if tavily_val is not False:
            instructions.append(
                "- Use web_browser tools only when you need to interact with a page "
                "(click buttons, fill forms, navigate dynamically). "
                "Do NOT use web_browser_go just to read content — use tavily_extract for that."
            )
        else:
            instructions.append(
                "- Use web_browser tools to read the content of a page and interact with it "
                "(click buttons, fill forms, navigate dynamically)."
            )

    web_surfer = react(
        name="web_surfer",
        description="Web research assistant",
        prompt=dedent(f"""
        You are an expert web researcher. Answer the question using these tools:
        {chr(10).join(instructions)}
        Note that all the questions have a valid answer, but will likely require browsing the web."""),
        tools=tools,
        compaction=CompactionEdit(threshold=0.9, keep_thinking_turns=1, keep_tool_uses=5, keep_tool_inputs=True),
        on_continue=stop_on_plain_text_answer if accept_plain_text_answer else None,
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


async def stop_on_plain_text_answer(state: AgentState) -> bool:
    """Experimental: terminate the agent loop when the model answers in plain text (e.g., "Exact Answer: ...") instead of calling submit().

    Some models are trained to reply with the final answer as a plain assistant message.
    """
    message = state.output.message
    if not message.tool_calls and "Exact Answer:" in message.text:
        return False
    return True


@solver
def basic_solver() -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.user_prompt.text = QUERY_TEMPLATE.format(
            Question=state.input_text,
        )
        return await generate(state)

    return solve


@metric
def browse_comp_accuracy() -> Metric:
    """Compute mean accuracy from the 'score' key in Score.value dict."""
    return mean_of("score", on_missing="skip")


@metric
def calibration_error(num_bins: int = 10) -> Metric:
    """Calculate the calibration error of a model's confidence scores.

    Reads 'score' and 'confidence' from Score.value dict.
    """
    to_float = value_to_float()

    def metric_func(scores: list[SampleScore]) -> float:
        if not scores:
            return 0.0

        predictions = []
        confidences = []

        for item in scores:
            value = cast(dict[str, Any], item.score.value)
            score_val = value.get("score", 0)
            predictions.append(to_float(score_val))
            confidences.append(value.get("confidence", 100) / 100)

        predictions_arr = np.array(predictions)
        confidences_arr = np.array(confidences)

        bin_edges = np.linspace(0.0, 1.0, num_bins + 1)
        bin_indices = np.digitize(confidences_arr, bin_edges, right=True) - 1
        calibration_error = 0.0
        for i in range(num_bins):
            bin_mask = bin_indices == i
            bin_size = np.sum(bin_mask)

            if bin_size > 0:
                bin_accuracy = np.mean(predictions_arr[bin_mask])
                bin_confidence = np.mean(confidences_arr[bin_mask])

                calibration_error += (bin_size / len(scores)) * abs(
                    bin_accuracy - bin_confidence
                )
        return calibration_error

    return metric_func


@scorer(
    metrics=[
        browse_comp_accuracy(),
        calibration_error(),
    ]
)
def browse_comp_scorer(
    scorer_model: inspect_model.Model,
    config: GenerateConfig | None = None,
) -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        grading_response = await scorer_model.generate(
            GRADER_TEMPLATE.format(
                question=state.input_text,
                response=state.output.completion,
                correct_answer=target.text,
            ),
            config=config or GenerateConfig(),
        )
        correct_match = re.search(r"correct: (yes|no)", grading_response.completion)
        # Default to "no" if no match
        is_correct = correct_match.group(1) if correct_match else "no"
        score_val = CORRECT if is_correct == "yes" else INCORRECT

        confidence_match = re.search(r"confidence: (\d+)", grading_response.completion)
        confidence = (
            min(int(confidence_match.group(1)), 100) if confidence_match else 100
        )

        reasoning_match = re.search(
            r"reasoning: (.*?)(?=\n\n|$)", grading_response.completion, re.DOTALL
        )
        explanation = reasoning_match.group(1).strip() if reasoning_match else "None"

        answer_match = re.search(
            r"extracted_final_answer: (.*)", grading_response.completion
        )
        answer = answer_match.group(1) if answer_match else "None"

        return Score(
            value={"score": score_val, "confidence": confidence},
            answer=answer,
            explanation=explanation,
        )

    return score

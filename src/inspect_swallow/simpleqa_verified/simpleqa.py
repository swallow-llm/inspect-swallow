from pathlib import Path
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.scorer import (
    Scorer,
)
from inspect_ai.solver import generate

from inspect_swallow.simpleqa_verified.dataset import simpleqa_verified_dataset
from inspect_swallow.simpleqa_verified.grader_templates import (
    SIMPLEQA_VERIFIED_GRADER_TEMPLATE,
)
from inspect_swallow.simpleqa_verified.scorer import (
    simpleqa_schema_tool_scorer,
    simpleqa_scorer,
)
from inspect_swallow.utils import load_eval_version

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)

ScorerChoice = Literal["tool", "original"]


@task
def simpleqa_verified(scorer: ScorerChoice = "tool") -> Task:
    """
    Inspect implementation for the SimpleQA Verified benchmark.

    Uses a tool-calling grader by default for robust, structured scoring.
    To reproduce the original paper's scoring methodology, pass
    ``-T scorer=original``.

    Generation config and grader model are not hardcoded. To apply the
    paper's defaults, use ``--generate-config`` and ``--model-role``:

    .. code-block:: bash

        inspect eval inspect_swallow/simpleqa_verified \
            --model-role 'grader={"model": "openai/gpt-4.1-2025-04-14", "temperature": 1.0}'

    Args:
        scorer: Scorer to use. "tool" (default) uses schema_tool_graded_scorer;
            "original" uses the paper's string-matching scorer.
    """
    return Task(
        dataset=simpleqa_verified_dataset(),
        solver=[generate()],
        scorer=_resolve_scorer(scorer, SIMPLEQA_VERIFIED_GRADER_TEMPLATE),
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )


def _resolve_scorer(scorer_choice: ScorerChoice, grader_template: str) -> Scorer:
    """Return the appropriate scorer based on the scorer choice.

    Args:
        scorer_choice: "tool" for schema_tool_graded_scorer (default),
            "original" for the paper's string-matching scorer.
        grader_template: The grader template to use.
    """
    if scorer_choice == "original":
        return simpleqa_scorer(grader_template=grader_template)
    return simpleqa_schema_tool_scorer(grader_template=grader_template)

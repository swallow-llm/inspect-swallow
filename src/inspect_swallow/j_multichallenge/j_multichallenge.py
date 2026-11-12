from pathlib import Path
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Metric,
    Score,
    Scorer,
    Target,
    accuracy,
    grouped,
    scorer,
    stderr,
)
from inspect_ai.solver import TaskState, generate
from pydantic import BaseModel, Field

from inspect_swallow.j_multichallenge.dataset import j_multichallenge_dataset
from inspect_swallow.j_multichallenge.grader_templates import (
    J_MULTICHALLENGE_GRADER_TEMPLATE,
    J_MULTICHALLENGE_TOOL_INSTRUCTIONS,
)
from inspect_swallow.utils import load_eval_version, schema_tool_graded_scorer

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)


class JMultiChallengeGraderSchema(BaseModel):
    reasoning: str = Field(description="判定に至った評価理由")
    verdict: Literal["YES", "NO"] = Field(
        description="モデルの回答が基準を満たすなら YES、満たさないなら NO"
    )


@task
def j_multichallenge(include_external_knowledge: bool = True) -> Task:
    """
    Inspect implementation for the J-MultiChallenge benchmark.

    The model answers the final user turn of each conversation once. A grader
    sees only that answer and the sample's YES/NO rubric question, and submits
    its verdict via a schema-validated tool call. A grader response that cannot
    be parsed is a sample error, not a NO.

    The grader model is not hardcoded: bind it to the ``grader`` model role.

    Args:
        include_external_knowledge: Keep the samples flagged
            ``REQUIRES_EXTERNAL_KNOWLEDGE``. Pass False to evaluate on the
            remaining samples.
    """
    return Task(
        dataset=j_multichallenge_dataset(
            include_external_knowledge=include_external_knowledge
        ),
        solver=generate(),
        scorer=j_multichallenge_scorer(),
        metrics=j_multichallenge_metrics(),
        sandbox=None,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )


@scorer(metrics=[accuracy(), stderr()])
def j_multichallenge_scorer() -> Scorer:
    """Grade the answer as CORRECT when the grader's verdict equals PASS_CRITERIA."""
    graded = schema_tool_graded_scorer(
        template=J_MULTICHALLENGE_GRADER_TEMPLATE,
        response_schema=JMultiChallengeGraderSchema,
        grade_map={"YES": "YES", "NO": "NO"},
        instructions=J_MULTICHALLENGE_TOOL_INSTRUCTIONS,
        grade_field="verdict",
        explanation_field="reasoning",
    )

    async def score(state: TaskState, target: Target) -> Score:
        result = await graded(state, target)
        pass_criteria = state.metadata["pass_criteria"]
        return Score(
            value=CORRECT if result.value == pass_criteria else INCORRECT,
            answer=result.answer,
            explanation=result.explanation,
            metadata={
                **(result.metadata or {}),
                "verdict": result.value,
                "pass_criteria": pass_criteria,
            },
        )

    return score


def j_multichallenge_metrics() -> list[Metric]:
    return [accuracy(), stderr(), grouped(accuracy(), "axis", all=False)]

import math
import re
from typing import Any, Literal, TypeGuard, cast

from inspect_ai.model import Model, get_model
from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    NOANSWER,
    Metric,
    SampleScore,
    Score,
    Scorer,
    Target,
    Value,
    metric,
    scorer,
)
from inspect_ai.solver import TaskState
from typing_extensions import NotRequired, TypedDict

from inspect_swallow.japanese_simpleqa.grader_templates import (
    SIMPLEQA_GRADER_TEMPLATE,
    SIMPLEQA_GRADING_INSTRUCTIONS,
    SIMPLEQA_TOOL_INSTRUCTIONS,
)
from inspect_swallow.utils.scorers import schema_tool_graded_scorer


@metric
def simpleqa_metric() -> Metric:
    def _is_float_dict_list(v: list[Any]) -> TypeGuard[list[dict[str, float]]]:
        return all(
            isinstance(d, dict) and all(isinstance(v, float) for v in d.values())
            for d in v
        )

    def metric(scores: list[SampleScore]) -> Value:
        # Remove scores that aren't of type dict[str, float]
        dict_scores = [sample_score.score.as_dict() for sample_score in scores]
        dict_scores = [
            s
            for s in dict_scores
            if isinstance(s, dict) and all(isinstance(v, float) for v in s.values())
        ]
        if not _is_float_dict_list(dict_scores):
            raise ValueError()

        num_scores = len(dict_scores)
        metrics: dict[str, float] = {
            "correct": sum(score["correct"] for score in dict_scores) / num_scores,
            "not_attempted": sum(score["not_attempted"] for score in dict_scores)
            / num_scores,
            "incorrect": sum(score["incorrect"] for score in dict_scores) / num_scores,
        }
        metrics["attempted"] = 1 - metrics["not_attempted"]

        total_attempted = metrics["correct"] + metrics["incorrect"]
        metrics["correct_given_attempted"] = (
            metrics["correct"] / total_attempted if total_attempted > 0 else 0
        )

        # Harmonic mean of correct and correct_given_attempted
        f_score_denom = metrics["correct"] + metrics["correct_given_attempted"]
        metrics["f_score"] = (
            2 * metrics["correct"] * metrics["correct_given_attempted"] / f_score_denom
            if f_score_denom > 0
            else 0
        )

        return cast(Value, metrics)

    return metric


@scorer(metrics=[simpleqa_metric()])
def simpleqa_scorer(
    grader_template: str = SIMPLEQA_GRADER_TEMPLATE,
    grade_parse: Literal["strict", "paper"] = "strict",
) -> Scorer:
    """Original SimpleQA string-matching scorer (paper faithful).

    The grader model returns a single letter: A (correct), B (incorrect),
    or C (not attempted).

    Based on the OpenAI simple-evals reference grader:
    https://github.com/openai/simple-evals/blob/652c89d/simpleqa_eval.py#L112

    Args:
        grader_template: The grader prompt template.
        grade_parse: Grade extraction mode.
            "strict" (default): extract the first standalone uppercase A/B/C
            token (word-boundary delimited), rejecting false positives where
            A/B/C appears inside a larger word (e.g. "No Answer").
            "paper": mirror the OpenAI simple-evals reference parse, which
            extracts the first uppercase A/B/C character anywhere in the
            response.

    This scorer stores the values in a dict, which allows the scores to be
    reduced across epochs, while retaining the distinction between Incorrect and
    Not Attempted. This is necessary to be able to calculate the `f_score` in
    ``simpleqa_metric``.
    """

    async def score(
        state: TaskState,
        target: Target,
    ) -> Score:
        grader_model = get_model(role="grader")

        grader_prompt = grader_template.format(
            question=state.input_text,
            criterion=target.text,
            answer=state.output.completion,
            instructions=SIMPLEQA_GRADING_INSTRUCTIONS,
        )

        result = await grader_model.generate(grader_prompt)
        raw_grade = result.completion

        if grade_parse == "paper":
            match = re.search(r"(A|B|C)", raw_grade)
        else:
            match = re.search(r"\b([ABC])\b", raw_grade)
        grade = match.group(1) if match else "C"

        value: Value = {
            "correct": 1.0 if grade == "A" else 0.0,
            "incorrect": 1.0 if grade == "B" else 0.0,
            "not_attempted": 1.0 if grade not in ("A", "B") else 0.0,
        }

        return Score(
            value=value,
            answer=state.output.completion,
            metadata={"grader_response": raw_grade},
        )

    return score


@metric
def simpleqa_tool_metric() -> Metric:
    """Metrics for the tool scorer: ``accuracy``/``stderr`` plus the SimpleQA
    ``f_score`` and the correct/incorrect/not_attempted breakdown.

    Reads the per-sample dict value stored by ``simpleqa_schema_tool_scorer``.
    ``accuracy`` equals ``correct`` (the fraction graded CORRECT); both are
    reported so the familiar accuracy/stderr pair is retained alongside the
    SimpleQA metric set.
    """

    def metric(scores: list[SampleScore]) -> Value:
        dict_scores = [sample_score.score.as_dict() for sample_score in scores]
        dict_scores = [
            s
            for s in dict_scores
            if isinstance(s, dict) and all(isinstance(v, float) for v in s.values())
        ]
        num_scores = len(dict_scores)
        if num_scores == 0:
            return cast(Value, {})

        correct = sum(s["correct"] for s in dict_scores) / num_scores
        incorrect = sum(s["incorrect"] for s in dict_scores) / num_scores
        not_attempted = sum(s["not_attempted"] for s in dict_scores) / num_scores
        attempted = 1 - not_attempted

        total_attempted = correct + incorrect
        correct_given_attempted = (
            correct / total_attempted if total_attempted > 0 else 0.0
        )
        f_score_denom = correct + correct_given_attempted
        f_score = (
            2 * correct * correct_given_attempted / f_score_denom
            if f_score_denom > 0
            else 0.0
        )

        # Standard error of the per-sample correctness (sample std / sqrt(n)),
        # matching inspect_ai's stderr() over the `correct` indicator.
        if num_scores > 1:
            variance = sum(
                (s["correct"] - correct) ** 2 for s in dict_scores
            ) / (num_scores - 1)
            stderr = math.sqrt(variance) / math.sqrt(num_scores)
        else:
            stderr = 0.0

        return cast(
            Value,
            {
                "accuracy": correct,
                "stderr": stderr,
                "correct": correct,
                "incorrect": incorrect,
                "not_attempted": not_attempted,
                "attempted": attempted,
                "correct_given_attempted": correct_given_attempted,
                "f_score": f_score,
            },
        )

    return metric


@scorer(metrics=[simpleqa_tool_metric()])
def simpleqa_schema_tool_scorer(
    grader_template: str = SIMPLEQA_GRADER_TEMPLATE,
    model: str | Model | None = None,
    model_role: str | None = "grader",
) -> Scorer:
    """SimpleQA-specific schema tool-calling scorer.

    The grader submits its verdict (``CORRECT``/``INCORRECT``/``NOT_ATTEMPTED``)
    via a schema-validated tool call, so no free-text parsing is needed. The
    per-sample grade is stored as a dict (like ``simpleqa_scorer``) so that
    ``simpleqa_tool_metric`` can report ``accuracy``/``stderr`` together with the
    SimpleQA ``f_score`` and the correct/incorrect/not_attempted breakdown, and
    so scores reduce correctly across epochs.
    """

    class SimpleQAGraderSchema(TypedDict):
        grade: Literal["CORRECT", "INCORRECT", "NOT_ATTEMPTED"]
        explanation: NotRequired[str]

    graded = schema_tool_graded_scorer(
        template=grader_template,
        response_schema=SimpleQAGraderSchema,
        instructions=SIMPLEQA_TOOL_INSTRUCTIONS,
        grade_field="grade",
        grade_map={
            "CORRECT": CORRECT,
            "INCORRECT": INCORRECT,
            "NOT_ATTEMPTED": NOANSWER,
        },
        model=model,
        model_role=model_role,
    )

    async def score(state: TaskState, target: Target) -> Score:
        result = await graded(state, target)
        grade = result.value
        value: Value = {
            "correct": 1.0 if grade == CORRECT else 0.0,
            "incorrect": 1.0 if grade == INCORRECT else 0.0,
            "not_attempted": 1.0 if grade == NOANSWER else 0.0,
        }
        return Score(
            value=value,
            answer=result.answer,
            explanation=result.explanation,
            metadata=result.metadata,
        )

    return score

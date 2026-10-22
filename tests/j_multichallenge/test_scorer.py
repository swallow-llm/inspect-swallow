"""J-MultiChallenge の採点のテスト。grader は mockllm で差し替える。"""

from inspect_ai import Task, eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.log import EvalLog
from inspect_ai.model import ModelOutput, get_model
from inspect_ai.scorer import CORRECT, INCORRECT
from inspect_ai.solver import generate

from inspect_swallow.j_multichallenge.dataset import record_to_sample
from inspect_swallow.j_multichallenge.grader_templates import (
    J_MULTICHALLENGE_GRADER_TEMPLATE,
)
from inspect_swallow.j_multichallenge.j_multichallenge import (
    j_multichallenge_metrics,
    j_multichallenge_scorer,
)


def _sample(question_id: str, axis: str, pass_criteria: str = "YES"):
    return record_to_sample(
        {
            "QUESTION_ID": question_id,
            "AXIS": axis,
            "CONVERSATION": [{"role": "user", "content": "デザートを教えて"}],
            "TARGET_QUESTION": "ナッツを含まないレシピですか？",
            "PASS_CRITERIA": pass_criteria,
            "IS_JAPANIZED": False,
            "REQUIRES_EXTERNAL_KNOWLEDGE": False,
            "JUDGE_REQUIRES_HISTORY": False,
        }
    )


def _verdict(verdict: str) -> ModelOutput:
    return ModelOutput.for_tool_call(
        model="mockllm/model",
        tool_name="submit",
        tool_arguments={"reasoning": "理由", "verdict": verdict},
    )


def _run(grader_outputs: list[ModelOutput], samples) -> EvalLog:
    task = Task(
        dataset=MemoryDataset(samples),
        solver=generate(),
        scorer=j_multichallenge_scorer(),
        metrics=j_multichallenge_metrics(),
    )
    grader = get_model("mockllm/model", custom_outputs=grader_outputs)
    [log] = eval(
        task,
        model="mockllm/model",
        model_roles={"grader": grader},
        max_samples=1,
        fail_on_error=False,
        display="none",
    )
    return log


def test_yes_is_correct_and_no_is_incorrect() -> None:
    log = _run(
        [_verdict("YES"), _verdict("NO")],
        [_sample("a", "INFERENCE_MEMORY"), _sample("b", "SELF_COHERENCE")],
    )
    assert log.samples is not None
    values = {s.id: s.scores["j_multichallenge_scorer"].value for s in log.samples}
    assert values == {"a": CORRECT, "b": INCORRECT}

    assert log.results is not None
    metrics = log.results.scores[0].metrics
    assert metrics["accuracy"].value == 0.5
    assert metrics["INFERENCE_MEMORY"].value == 1.0
    assert metrics["SELF_COHERENCE"].value == 0.0


def test_pass_criteria_no_inverts_the_verdict() -> None:
    log = _run(
        [_verdict("NO"), _verdict("YES")],
        [
            _sample("a", "INFERENCE_MEMORY", pass_criteria="NO"),
            _sample("b", "INFERENCE_MEMORY", pass_criteria="NO"),
        ],
    )
    assert log.samples is not None
    scores = {s.id: s.scores["j_multichallenge_scorer"] for s in log.samples}
    assert {k: v.value for k, v in scores.items()} == {"a": CORRECT, "b": INCORRECT}
    assert scores["a"].metadata is not None
    assert scores["a"].metadata["verdict"] == "NO"
    assert scores["a"].metadata["pass_criteria"] == "NO"


def test_grader_without_tool_call_is_sample_error() -> None:
    log = _run(
        [ModelOutput.from_content(model="mockllm/model", content="YES")],
        [_sample("a", "INFERENCE_MEMORY")],
    )
    assert log.samples is not None
    [sample] = log.samples
    assert sample.error is not None
    assert "did not submit a tool call" in sample.error.message
    assert not sample.scores


def test_verdict_outside_schema_is_sample_error() -> None:
    log = _run([_verdict("MAYBE")], [_sample("a", "INFERENCE_MEMORY")])
    assert log.samples is not None
    [sample] = log.samples
    assert sample.error is not None
    assert "schema validation" in sample.error.message


def test_template_formats() -> None:
    rendered = J_MULTICHALLENGE_GRADER_TEMPLATE.format(
        answer="回答 {x}", criterion="基準", instructions="指示"
    )
    assert "回答 {x}" in rendered
    assert "<CRITERIA>\n基準\n</CRITERIA>" in rendered
    assert rendered.endswith("指示")

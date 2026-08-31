"""nl_assertions judge の採点ロジックとゲートのテスト。

judge の判定そのもの（LLM の挙動）は単体テストの対象外で、ここで検証するのは
payload から Score への変換と、model を呼ばずに済ませる分岐だけ。
"""

import asyncio

from inspect_ai.scorer import CORRECT, INCORRECT, Target
from inspect_ai.solver import TaskState
from pydantic import TypeAdapter

from inspect_swallow.j_tau.common.metadata import Tau2MetaData
from inspect_swallow.j_tau.common.scorer import (
    NL_ASSERTIONS_TEMPLATE,
    NLAssertionResults,
    _all_expectations_met,
    nl_assertions_judge,
)
from inspect_swallow.j_tau.data_model.tasks import Task
from inspect_swallow.j_tau.retail.dataset import read_dataset
from inspect_swallow.utils.scorers import _inline_schema_refs


def _check(outcome: str, met: bool) -> dict[str, object]:
    return {"expectedOutcome": outcome, "reasoning": "reason", "metExpectation": met}


def test_all_met_is_correct() -> None:
    score = _all_expectations_met({"results": [_check("A", True), _check("B", True)]})
    assert score.value == CORRECT
    assert score.metadata is not None
    assert len(score.metadata["nl_assertions"]) == 2


def test_any_unmet_is_incorrect() -> None:
    score = _all_expectations_met({"results": [_check("A", True), _check("B", False)]})
    assert score.value == INCORRECT
    assert score.explanation is not None
    assert "B" in score.explanation


def test_template_has_no_literal_braces() -> None:
    """テンプレートが .format を通ること。JSON 例を持ち込むと壊れる。"""
    rendered = NL_ASSERTIONS_TEMPLATE.format(
        conversation='tool: {"status": "配達済み"}',
        expected_outcomes="- Agent should do X.",
    )
    assert '{"status": "配達済み"}' in rendered
    assert "- Agent should do X." in rendered


def test_schema_keeps_item_structure() -> None:
    """$defs が展開され、judge に渡る schema が items を保つこと。"""
    schema = _inline_schema_refs(TypeAdapter(NLAssertionResults).json_schema())
    items = schema["properties"]["results"]["items"]
    assert set(items["properties"]) == {
        "expectedOutcome",
        "reasoning",
        "metExpectation",
    }
    assert items["properties"]["metExpectation"]["description"]


def _state_for(sample_id: str) -> TaskState:
    sample = next(s for s in read_dataset("RetailAgent", shuffle=False) if s.id == sample_id)
    return TaskState(
        model="mockllm/model",
        sample_id=sample.id,
        epoch=1,
        input=sample.input,
        messages=[],
        metadata=sample.metadata,
    )


def test_gate_passes_task_without_nl_assertions() -> None:
    """nl_assertions が空のタスクは model を呼ばずに CORRECT を返すこと。"""
    dataset = read_dataset("RetailAgent", shuffle=False)
    empty = next(
        s
        for s in dataset
        if not (
            Tau2MetaData.model_validate(s.metadata).task.evaluation_criteria.nl_assertions
        )
    )
    scorer = nl_assertions_judge()
    score = asyncio.run(scorer(_state_for(str(empty.id)), Target("")))
    assert score.value == CORRECT
    assert "No nl_assertions" in (score.explanation or "")


def test_task_model_accepts_every_retail_record() -> None:
    """judge が読む evaluation_criteria が全タスクでパースできること。"""
    for sample in read_dataset("RetailAgent", shuffle=False):
        task = Task.model_validate(sample.metadata["task"])
        assert task.evaluation_criteria is not None

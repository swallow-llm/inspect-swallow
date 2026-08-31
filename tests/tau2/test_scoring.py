"""採点構成のテスト。

`reward_basis` に含まれない採点器がモデルを呼ばずに CORRECT を返すこと、および
judge のプロンプトとスキーマが崩れていないことを確認する。
"""

import asyncio
from typing import Any, Callable

import pytest
from inspect_ai.scorer import CORRECT, INCORRECT, Scorer, Target
from inspect_ai.solver import TaskState
from pydantic import TypeAdapter

from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.common.scorer import (
    NL_ASSERTIONS_TEMPLATE,
    NLAssertionResults,
    all_expectations_met,
    db_match,
    nl_assertions_judge,
    score_communicated_info,
)
from inspect_swallow.tau2.data_model.tasks import RewardType
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.telecom.dataset import read_dataset as read_telecom_dataset
from inspect_swallow.tau2.telecom.scorer import env_assertions
from inspect_swallow.utils.scorers import _inline_schema_refs

JUDGE_FIELDS = {"reasoning", "metExpectation", "expectedOutcome"}

DOMAINS = [
    ("airline", read_airline_dataset, "AirlineAgent"),
    ("retail", read_retail_dataset, "RetailAgent"),
    ("telecom", read_telecom_dataset, "TelecomAgent"),
]


def _check(outcome: str, met: bool) -> dict[str, object]:
    return {"expectedOutcome": outcome, "reasoning": "reason", "metExpectation": met}


def _state(sample: Any) -> TaskState:
    return TaskState(
        model="mockllm/model",
        sample_id=sample.id,
        epoch=1,
        input=sample.input,
        messages=[],
        metadata=sample.metadata,
    )


def _samples_by_basis(
    read_dataset: Callable[..., Any], instance: str, basis: RewardType, included: bool
) -> list[Any]:
    samples = []
    for sample in read_dataset(instance, shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        if (basis in criteria.reward_basis) is included:
            samples.append(sample)
    return samples


def test_judge_template_survives_formatting() -> None:
    rendered = NL_ASSERTIONS_TEMPLATE.format(
        conversation='tool: {"status": "delivered"}',
        expected_outcomes="['Agent should do X.']",
    )
    assert '{"status": "delivered"}' in rendered
    assert "['Agent should do X.']" in rendered


def test_judge_schema_keeps_item_structure() -> None:
    schema = _inline_schema_refs(TypeAdapter(NLAssertionResults).json_schema())
    items = schema["properties"]["results"]["items"]
    assert set(items["properties"]) == JUDGE_FIELDS


def test_all_expectations_met() -> None:
    met = all_expectations_met({"results": [_check("A", True), _check("B", True)]})
    assert met.value == CORRECT
    assert met.metadata is not None
    assert len(met.metadata["nl_assertions"]) == 2

    unmet = all_expectations_met({"results": [_check("A", True), _check("B", False)]})
    assert unmet.value == INCORRECT
    assert "B" in (unmet.explanation or "")


@pytest.mark.parametrize(("domain", "read_dataset", "instance"), DOMAINS)
def test_nl_assertions_gate(
    domain: str, read_dataset: Callable[..., Any], instance: str
) -> None:
    scorer = nl_assertions_judge()
    for sample in read_dataset(instance, shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        if RewardType.NL_ASSERTION in criteria.reward_basis and criteria.nl_assertions:
            continue
        score = asyncio.run(scorer(_state(sample), Target("")))
        assert score.value == CORRECT, f"{domain} {sample.id}"


SCORER_BASES = [
    ("db_match_airline", lambda: db_match(domain="airline"), RewardType.DB),
    ("db_match_retail", lambda: db_match(domain="retail"), RewardType.DB),
    ("score_communicated_info", score_communicated_info, RewardType.COMMUNICATE),
    ("nl_assertions_judge", nl_assertions_judge, RewardType.NL_ASSERTION),
    ("env_assertions", env_assertions, RewardType.ENV_ASSERTION),
]


def _state_without_basis(sample: Any, basis: RewardType) -> TaskState:
    metadata = Tau2MetaData.model_validate(sample.metadata).model_dump()
    criteria = metadata["task"]["evaluation_criteria"]
    criteria["reward_basis"] = [
        value for value in criteria["reward_basis"] if value != basis
    ]
    state = _state(sample)
    state.metadata = metadata
    return state


@pytest.mark.parametrize(("label", "scorer_factory", "basis"), SCORER_BASES)
@pytest.mark.parametrize(("domain", "read_dataset", "instance"), DOMAINS)
def test_scorers_follow_reward_basis(
    label: str,
    scorer_factory: Callable[[], Scorer],
    basis: RewardType,
    domain: str,
    read_dataset: Callable[..., Any],
    instance: str,
) -> None:
    sample = read_dataset(instance, shuffle=False)[0]
    scorer = scorer_factory()
    score = asyncio.run(scorer(_state_without_basis(sample, basis), Target("")))
    assert score.value == CORRECT, f"{label} on {domain}"
    assert basis.value in (score.explanation or ""), f"{label} on {domain}"


@pytest.mark.parametrize(("label", "scorer_factory", "basis"), SCORER_BASES)
@pytest.mark.parametrize(("domain", "read_dataset", "instance"), DOMAINS)
def test_scorers_pass_tasks_that_omit_their_basis(
    label: str,
    scorer_factory: Callable[[], Scorer],
    basis: RewardType,
    domain: str,
    read_dataset: Callable[..., Any],
    instance: str,
) -> None:
    excluded = _samples_by_basis(read_dataset, instance, basis, included=False)
    if not excluded:
        pytest.skip(f"{domain} declares {basis.value} for every task")
    scorer = scorer_factory()
    for sample in excluded:
        score = asyncio.run(scorer(_state(sample), Target("")))
        assert score.value == CORRECT, f"{label} {domain} {sample.id}"
        assert basis.value in (score.explanation or ""), f"{label} {domain} {sample.id}"

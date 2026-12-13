"""Regression tests for the SQL scorer using the cached Harbor verifier schema."""

import asyncio
from unittest.mock import AsyncMock, call

import pytest
from inspect_ai.model import ModelName
from inspect_ai.scorer import Score, Target
from inspect_ai.solver import TaskState

from inspect_swallow.enterpriseops_gym import scorer
from inspect_swallow.enterpriseops_gym.environment import STORE_DB_ID_KEY, STORE_INIT_OK_KEY


def verifier(name, comparison, expected):
    return {
        "name": name,
        "validation_config": {
            "query": f"SELECT {name}",
            "comparison_type": comparison,
            "expected_value": expected,
        },
    }


def run_score(verifiers, *, initialized: bool = True, database_id: str | None = "sample-db") -> Score:
    store: dict[str, bool | str] = {STORE_INIT_OK_KEY: initialized}
    if database_id is not None:
        store[STORE_DB_ID_KEY] = database_id
    state = TaskState(
        model=ModelName("mockllm/model"),
        sample_id="sql-sample",
        epoch=1,
        input="",
        messages=[],
        metadata={"verifiers": verifiers},
        store=store,
    )
    score = asyncio.run(scorer.enterpriseops_scorer()(state, Target("")))
    assert score is not None
    return score


@pytest.fixture
def relay(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(scorer, "run_relay", mock)
    return mock


@pytest.mark.parametrize(
    ("comparison", "payload", "expected", "actual", "passed"),
    [
        ("equals", {"data": [{"count": 1}]}, 1, 1, True),
        ("equals", {"rows": [{"count": 0}]}, 1, 0, False),
        ("greater_than", {"result": [3]}, 2, 3, True),
        ("greater_than", [2], 2, 2, False),
        ("less_than", [{"count": 1}], 2, 1, True),
        ("less_than", 2, 2, 2, False),
        ("contains", {"rows": [{"note": "case closed"}]}, "closed", "case closed", True),
        ("contains", {"note": "case open"}, "closed", "case open", False),
    ],
)
def test_sql_comparison(relay, comparison, payload, expected, actual, passed):
    relay.return_value = {"status": 200, "data": payload}
    score = run_score([verifier("observed", comparison, expected)])

    assert score.metadata is not None
    result = score.metadata["results"]["observed"]
    assert result["actual"] == actual
    assert result["passed"] is passed
    assert score.value == {"accuracy": float(passed), "verifier_accuracy": float(passed)}


@pytest.mark.parametrize(("second_count", "accuracy", "rate"), [(1, 1.0, 1.0), (0, 0.0, 0.5)])
def test_multiple_verifiers(relay, second_count, accuracy, rate):
    names = ["assigned", "resolved"]
    relay.side_effect = [
        {"status": 200, "data": {"rows": [{"count": count}]}} for count in (1, second_count)
    ]
    score = run_score([verifier(name, "equals", 1) for name in names])

    assert score.value == {"accuracy": accuracy, "verifier_accuracy": rate}
    assert relay.await_args_list == [
        call(
            {"op": "sql", "query": f"SELECT {name}", "headers": {"x-database-id": "sample-db"}, "timeout": 60},
            timeout=60,
        )
        for name in names
    ]


@pytest.mark.parametrize(
    ("initialized", "database_id", "message"),
    [(False, "sample-db", "initialization did not complete"), (True, None, "Missing database_id")],
)
def test_invalid_state_raises_sample_error(relay, initialized, database_id, message):
    with pytest.raises(RuntimeError, match=message):
        run_score([verifier("observed", "equals", 1)], initialized=initialized, database_id=database_id)
    relay.assert_not_awaited()


@pytest.mark.parametrize(
    "response",
    [{"status": 503, "data": 1}, {"status": 200, "data": None}, {"status": 200}],
    ids=["http-failure", "null-payload", "missing-payload"],
)
def test_sql_failure_raises_sample_error(relay, response):
    relay.return_value = response
    with pytest.raises(RuntimeError, match="SQL verifier 'observed' failed"):
        run_score([verifier("observed", "equals", 1)])

"""inspect_evals の複製に対して入れた変更が入っていることの確認。

各テストは対応する変更を巻き戻すと red になる。
"""

import ast
import asyncio
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from inspect_ai.agent import AgentState
from inspect_ai.model import ChatMessageUser, ModelOutput
from inspect_ai.model._model import AttemptTimeoutError
from inspect_ai.model._providers.openrouter import OpenRouterError
from inspect_ai.util import LimitExceededError, Store, store
from openai import RateLimitError

from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.common import agents as common_agents
from inspect_swallow.tau2.common.agents import (
    CustomerServiceAgentConfig,
    get_user_simulator_agent,
)
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.common.scorer import (
    get_expected_db,
    replay_actions_into_fresh_db,
)
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.retail.RetailAgentTools import RetailAgentTools
from inspect_swallow.tau2.retail.tools import all_retail_tools, get_retail_tools
from inspect_swallow.tau2.telecom.TelecomUserTools import TelecomUserTools

REPO_ROOT = Path(__file__).parents[2]
AGENTS_SOURCE = Path(common_agents.__file__)
MULTI_ITEM_MODIFY_TASKS = ["20", "21", "36", "37", "100"]


def _response(status: int) -> httpx.Response:
    return httpx.Response(
        status, request=httpx.Request("POST", "https://example.invalid")
    )


class _RaisingModel:
    def __init__(self, error: BaseException) -> None:
        self.error = error

    async def generate_loop(self, *args: Any, **kwargs: Any) -> ModelOutput:
        raise self.error


def _agent_with_model(error: BaseException, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(
        common_agents, "get_model", lambda *args, **kwargs: _RaisingModel(error)
    )
    return get_user_simulator_agent(
        config=CustomerServiceAgentConfig(
            get_domain_policy=lambda: "policy",
            tools=[],
            instance="LimitTest",
        ),
        message_limit=2,
    )


def _initial_state() -> AgentState:
    return AgentState(messages=[ChatMessageUser(content="hello")])


def test_limit_exceeded_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    limit_error = LimitExceededError("message", value=3, limit=2)
    agent = _agent_with_model(limit_error, monkeypatch)
    with pytest.raises(LimitExceededError):
        asyncio.run(agent(_initial_state()))


@pytest.mark.parametrize(
    "error",
    [
        RateLimitError("429", response=_response(429), body=None),
        OpenRouterError({"code": 400, "message": "input too long"}),
        AttemptTimeoutError(30),
        RuntimeError("boom"),
    ],
    ids=["rate_limit", "openrouter", "timeout", "runtime"],
)
def test_every_error_reaches_the_sample(
    error: Exception, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = _agent_with_model(error, monkeypatch)
    with pytest.raises(type(error)):
        asyncio.run(agent(_initial_state()))


def test_no_temperature_override() -> None:
    tree = ast.parse(AGENTS_SOURCE.read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "get_model"
    ]
    assert calls, "get_model is no longer called"
    for call in calls:
        assert {keyword.arg for keyword in call.keywords} <= {"role"}, (
            "get_model must not pin generation config"
        )


def test_set_apn_settings_rejects_invalid_input() -> None:
    tools = TelecomUserTools(instance="ApnTest")
    tools.initialize()
    response = tools.set_apn_settings({"apn_name": "not-a-valid-apn"})
    assert response.startswith("Failed to set APN settings")
    assert "Status Bar:" in response


def test_set_apn_settings_accepts_valid_input() -> None:
    tools = TelecomUserTools(instance="ApnValidTest")
    tools.initialize()
    response = tools.set_apn_settings({"apn_name": "internet"})
    assert response.startswith("APN settings set to: internet")


@pytest.mark.parametrize(
    ("domain", "read_dataset", "instance"),
    [
        ("airline", read_airline_dataset, "AirlineAgent"),
        ("retail", read_retail_dataset, "RetailAgent"),
    ],
)
def test_expected_db_does_not_touch_the_sample_store(
    domain: str, read_dataset: Any, instance: str
) -> None:
    dataset = read_dataset(instance, shuffle=False)
    before = dict(store()._data)
    for sample in dataset:
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        get_expected_db(domain, criteria.actions or [])
    assert dict(store()._data) == before


@pytest.mark.parametrize(
    ("domain", "read_dataset", "instance"),
    [
        ("airline", read_airline_dataset, "AirlineAgent"),
        ("retail", read_retail_dataset, "RetailAgent"),
    ],
)
def test_expected_db_isolation_preserves_every_hash(
    domain: str, read_dataset: Any, instance: str
) -> None:
    for sample in read_dataset(instance, shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        actions = criteria.actions or []
        isolated = get_expected_db(domain, actions)
        ambient = replay_actions_into_fresh_db(domain, actions)
        assert isolated.db.get_hash() == ambient.db.get_hash(), sample.id


def test_retail_has_16_tools() -> None:
    assert len(all_retail_tools) == 16
    assert "get_item_details" in {tool.__name__ for tool in all_retail_tools}


def test_get_item_details_returns_every_variant() -> None:
    tools = RetailAgentTools(instance="ItemDetailsTest")
    tools.initialize()
    seen = 0
    for product in tools.db.products.values():
        for item_id, variant in product.variants.items():
            assert tools.get_item_details(item_id) == variant.model_dump_json()
            seen += 1
    assert seen > 0


@pytest.mark.parametrize("task_id", MULTI_ITEM_MODIFY_TASKS)
def test_modify_pending_order_items_keeps_each_variant(task_id: str) -> None:
    dataset = read_retail_dataset("RetailAgent", shuffle=False)
    sample = next(sample for sample in dataset if sample.id == task_id)
    criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
    assert criteria is not None
    actions = criteria.actions or []
    modified_orders = [
        action.arguments["order_id"]
        for action in actions
        if action.name == "modify_pending_order_items"
    ]
    assert modified_orders, f"retail {task_id} does not modify a pending order"

    expected_db = get_expected_db("retail", actions)
    pristine = get_retail_tools()
    for order_id in modified_orders:
        order = expected_db.db.orders[order_id]
        for item in order.items:
            variant = pristine.db.products[item.product_id].variants[item.item_id]
            assert item.price == variant.price, f"{order_id}/{item.item_id}"
            assert item.options == variant.options, f"{order_id}/{item.item_id}"


def test_multi_item_modify_is_order_independent() -> None:
    order_id, item_ids, new_item_ids, payment = _first_multi_item_modify()
    forward = _replay_modify(order_id, item_ids, new_item_ids, payment)
    reversed_order = _replay_modify(
        order_id, item_ids[::-1], new_item_ids[::-1], payment
    )
    assert forward == reversed_order


def _first_multi_item_modify() -> tuple[str, list[str], list[str], str]:
    dataset = read_retail_dataset("RetailAgent", shuffle=False)
    for task_id in MULTI_ITEM_MODIFY_TASKS:
        sample = next(sample for sample in dataset if sample.id == task_id)
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        for action in criteria.actions or []:
            if action.name != "modify_pending_order_items":
                continue
            if len(action.arguments["item_ids"]) < 2:
                continue
            return (
                action.arguments["order_id"],
                action.arguments["item_ids"],
                action.arguments["new_item_ids"],
                action.arguments["payment_method_id"],
            )
    pytest.skip("no multi-item modify_pending_order_items in the gold actions")


def _replay_modify(
    order_id: str, item_ids: list[str], new_item_ids: list[str], payment: str
) -> dict[str, tuple[float, dict[str, str]]]:
    tools = RetailAgentTools(
        instance=f"ModifyTest_{order_id}_{'-'.join(item_ids)}", store=Store()
    )
    tools.initialize()
    tools.modify_pending_order_items(order_id, item_ids, new_item_ids, payment)
    return {
        item.item_id: (item.price, item.options)
        for item in tools.db.orders[order_id].items
    }


def test_module_paths_are_rewritten() -> None:
    """複製元の `inspect_evals.tau2` への import が残っていないこと。"""
    command = ["git", "grep", "-l", "-F", "inspect_evals.tau2"]
    result = subprocess.run(
        [*command, "--", "src/inspect_swallow/tau2"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    hits = result.stdout.split()
    assert hits == [], f"unrewritten imports in: {hits}"

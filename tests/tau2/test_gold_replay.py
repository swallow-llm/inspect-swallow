"""正解操作の再生と、ポリシー適合の検査。

`get_expected_db` が握り潰す例外の数を固定し、正解の引数が airline / retail の
ポリシー条文と整合することを確認する。データを差し替えたときに逸脱が増えたら落ちる。
"""

import ast
from contextvars import copy_context
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest
from inspect_ai.tool import ToolError
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store

from inspect_swallow.tau2.airline.AirlineAgentTools import AirlineAgentTools
from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.common import scorer as common_scorer
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.data_model.tasks import Action
from inspect_swallow.tau2.retail.data_model import GiftCard
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.retail.RetailAgentTools import RetailAgentTools

NON_DATABASE_ACTIONS = {"calculate", "transfer_to_human_agents"}

EXPECTED_TOOL_ERRORS = 18

FREE_CHECKED_BAGS = {
    "regular": {"basic_economy": 0, "economy": 1, "business": 2},
    "silver": {"basic_economy": 1, "economy": 2, "business": 3},
    "gold": {"basic_economy": 2, "economy": 3, "business": 4},
}

ORDER_PRECONDITIONS = {
    "cancel_pending_order": "pending",
    "modify_pending_order_items": "pending",
    "modify_pending_order_address": "pending",
    "modify_pending_order_payment": "pending",
    "exchange_delivered_order_items": "delivered",
    "return_delivered_order_items": "delivered",
}

KNOWN_POLICY_DEVIATIONS = {
    ("retail", "64", "exchange_delivered_order_items", "order status"),
    (
        "retail",
        "105",
        "exchange_delivered_order_items",
        "gift card balance below the price difference",
    ),
}

DOMAINS: list[tuple[str, Callable[..., Any], str, Any]] = [
    ("airline", read_airline_dataset, "AirlineAgent", AirlineAgentTools),
    ("retail", read_retail_dataset, "RetailAgent", RetailAgentTools),
]


def _gold_actions(
    read_dataset: Callable[..., Any], instance: str
) -> Iterator[tuple[str, list[Action]]]:
    for sample in read_dataset(instance, shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        yield str(sample.id), criteria.actions or []


def _replay(
    tools_class: Any,
    instance: str,
    actions: list[Action],
    inspect_action: Callable[[Any, Action], list[str]] | None = None,
) -> tuple[list[str], list[str]]:
    """正解操作を専用ストアで再生し、捕まえた ToolError と逸脱を返す。"""

    def run() -> tuple[list[str], list[str]]:
        init_subtask_store(Store())
        tools = tools_class(instance=instance)
        tools.initialize()
        tool_errors: list[str] = []
        deviations: list[str] = []
        for action in actions:
            if action.name in NON_DATABASE_ACTIONS:
                continue
            if inspect_action is not None:
                deviations.extend(
                    f"{action.name}\t{reason}"
                    for reason in inspect_action(tools, action)
                )
            try:
                tools.__getattribute__(action.name)(**action.arguments)
            except ToolError as error:
                tool_errors.append(f"{action.name}: {error}")
        return tool_errors, deviations

    return copy_context().run(run)


def _check_airline_action(tools: Any, action: Action) -> list[str]:
    if action.name == "book_reservation":
        return _check_booking(tools, action.arguments)
    if action.name == "update_reservation_baggages":
        return _check_baggage_update(tools, action.arguments)
    return []


def _free_allowance(tools: Any, user_id: str, cabin: str, passengers: int) -> int:
    membership = tools.db.users[user_id].membership
    return FREE_CHECKED_BAGS[membership][cabin] * passengers


def _check_booking(tools: Any, arguments: dict[str, Any]) -> list[str]:
    deviations: list[str] = []
    user_id = arguments["user_id"]
    if user_id not in tools.db.users:
        return ["unknown user"]

    passengers = len(arguments["passengers"])
    allowance = _free_allowance(tools, user_id, arguments["cabin"], passengers)
    total = arguments["total_baggages"]
    nonfree = arguments["nonfree_baggages"]
    if nonfree != max(0, total - allowance):
        deviations.append(
            f"baggage allowance: total={total} nonfree={nonfree} free={allowance}"
        )

    payments = [
        payment["payment_id"].rsplit("_", 1)[0]
        for payment in arguments["payment_methods"]
    ]
    if payments.count("certificate") > 1:
        deviations.append("more than one certificate")
    if payments.count("credit_card") > 1:
        deviations.append("more than one credit card")
    if payments.count("gift_card") > 3:
        deviations.append("more than three gift cards")
    for payment in arguments["payment_methods"]:
        if payment["payment_id"] not in tools.db.users[user_id].payment_methods:
            deviations.append(f"payment method not in profile: {payment['payment_id']}")
    return deviations


def _check_baggage_update(tools: Any, arguments: dict[str, Any]) -> list[str]:
    reservation_id = arguments["reservation_id"]
    if reservation_id not in tools.db.reservations:
        return ["unknown reservation"]
    reservation = tools.db.reservations[reservation_id]
    if arguments["total_baggages"] < reservation.total_baggages:
        return ["checked bags removed"]
    allowance = _free_allowance(
        tools, reservation.user_id, reservation.cabin, len(reservation.passengers)
    )
    nonfree = arguments["nonfree_baggages"]
    total = arguments["total_baggages"]
    if nonfree != max(0, total - allowance):
        return [f"baggage allowance: total={total} nonfree={nonfree} free={allowance}"]
    return []


def _check_retail_action(tools: Any, action: Action) -> list[str]:
    deviations: list[str] = []
    arguments = action.arguments
    order_id = arguments.get("order_id")
    if order_id is None or order_id not in tools.db.orders:
        return deviations
    order = tools.db.orders[order_id]

    required_status = ORDER_PRECONDITIONS.get(action.name)
    if required_status is not None and required_status not in order.status:
        deviations.append("order status")

    payment_method_id = arguments.get("payment_method_id")
    if payment_method_id is not None:
        user = tools.db.users[order.user_id]
        if payment_method_id not in user.payment_methods:
            deviations.append("payment method not owned by the ordering user")

    if action.name not in {
        "exchange_delivered_order_items",
        "modify_pending_order_items",
    }:
        return deviations

    difference = 0.0
    for item_id, new_item_id in zip(arguments["item_ids"], arguments["new_item_ids"]):
        item = next((item for item in order.items if item.item_id == item_id), None)
        if item is None:
            deviations.append(f"item not in the order: {item_id}")
            continue
        variants = tools.db.products[item.product_id].variants
        if new_item_id not in variants:
            deviations.append(f"different product: {item_id} -> {new_item_id}")
            continue
        if not variants[new_item_id].available:
            deviations.append(f"item out of stock: {new_item_id}")
        difference += variants[new_item_id].price - item.price

    if payment_method_id is not None and difference > 0:
        payment_method = tools.db.users[order.user_id].payment_methods.get(
            payment_method_id
        )
        if isinstance(payment_method, GiftCard) and payment_method.balance < difference:
            deviations.append("gift card balance below the price difference")
    return deviations


def test_gold_replay_only_swallows_tool_errors() -> None:
    tree = ast.parse(Path(common_scorer.__file__).read_text(encoding="utf-8"))
    handlers = [
        handler
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "replay_actions_into_fresh_db"
        for handler in ast.walk(node)
        if isinstance(handler, ast.ExceptHandler)
    ]
    assert [
        ast.unparse(handler.type) if handler.type else "bare" for handler in handlers
    ] == ["ToolError"]


def test_gold_replay_exception_count() -> None:
    total = 0
    for domain, read_dataset, instance, tools_class in DOMAINS:
        for task_id, actions in _gold_actions(read_dataset, instance):
            tool_errors, _ = _replay(tools_class, f"gold_{domain}_{task_id}", actions)
            total += len(tool_errors)
    assert total == EXPECTED_TOOL_ERRORS


@pytest.mark.parametrize(
    ("domain", "read_dataset", "instance", "tools_class", "inspect_action"),
    [
        (
            "airline",
            read_airline_dataset,
            "AirlineAgent",
            AirlineAgentTools,
            _check_airline_action,
        ),
        (
            "retail",
            read_retail_dataset,
            "RetailAgent",
            RetailAgentTools,
            _check_retail_action,
        ),
    ],
)
def test_policy_conformance(
    domain: str,
    read_dataset: Callable[..., Any],
    instance: str,
    tools_class: Any,
    inspect_action: Callable[[Any, Action], list[str]],
) -> None:
    observed: set[tuple[str, str, str, str]] = set()
    for task_id, actions in _gold_actions(read_dataset, instance):
        _, deviations = _replay(
            tools_class, f"policy_{domain}_{task_id}", actions, inspect_action
        )
        for deviation in deviations:
            tool_name, reason = deviation.split("\t", 1)
            observed.add((domain, task_id, tool_name, reason))

    allowed = {entry for entry in KNOWN_POLICY_DEVIATIONS if entry[0] == domain}
    assert observed == allowed, (
        f"new={sorted(observed - allowed)} resolved={sorted(allowed - observed)}"
    )

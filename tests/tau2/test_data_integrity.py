"""同梱データの整合性と、上流データを差し替えたときに動く床の検知。"""

from collections import Counter
from contextvars import copy_context
from typing import Any, Callable

import pytest
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store

from inspect_swallow.tau2.airline.AirlineAgentTools import AirlineAgentTools
from inspect_swallow.tau2.airline.data_model import FlightDB
from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.common.scorer import get_expected_db
from inspect_swallow.tau2.data_model.tasks import RewardType, Task
from inspect_swallow.tau2.retail.data_model import RetailDB
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.retail.RetailAgentTools import RetailAgentTools
from inspect_swallow.tau2.telecom.dataset import read_dataset as read_telecom_dataset
from inspect_swallow.tau2.telecom.environment import (
    TelecomEnvironmentConfig,
    get_environment,
)
from inspect_swallow.tau2.telecom.solver import perform_action
from inspect_swallow.tau2.telecom.TelecomAgentTools import TelecomAgentTools
from inspect_swallow.tau2.telecom.TelecomUserTools import TelecomUserTools
from inspect_swallow.tau2.utils import TAU2_DATA_DIR, load_file

DOMAIN_DIR = TAU2_DATA_DIR / "domains"

BASE_SPLIT_COUNTS = [
    ("airline", read_airline_dataset, "AirlineAgent", 50),
    ("retail", read_retail_dataset, "RetailAgent", 114),
    ("telecom", read_telecom_dataset, "TelecomAgent", 114),
]

REWARD_BASIS_DISTRIBUTION = [
    ("airline", "airline/tasks.json", {("DB", "COMMUNICATE"): 50}),
    ("retail", "retail/tasks.json", {("DB", "NL_ASSERTION"): 112, ("DB",): 2}),
    (
        "telecom",
        "telecom/tasks.json.gz",
        {("ENV_ASSERTION",): 2253, ("ENV_ASSERTION", "ACTION"): 32},
    ),
]

NOOP_BASELINE = [
    ("airline", read_airline_dataset, "AirlineAgent", 23),
    ("retail", read_retail_dataset, "RetailAgent", 6),
    ("telecom", read_telecom_dataset, "TelecomAgent", 0),
]


def _writes_nothing(domain: str, task: Task, pristine_hash: str) -> bool:
    criteria = task.evaluation_criteria
    assert criteria is not None
    expected = get_expected_db(domain, criteria.actions or [])
    return expected.db.get_hash() == pristine_hash


def _telecom_assertions_hold_without_the_agent(task: Task) -> bool:
    criteria = task.evaluation_criteria
    assert criteria is not None

    def replay() -> bool:
        init_subtask_store(Store())
        environment = get_environment(TelecomEnvironmentConfig())
        if task.initial_state is not None:
            for action in task.initial_state.initialization_actions or []:
                perform_action(environment, action)
        for assertion in criteria.env_assertions or []:
            tools = (
                environment.tools
                if assertion.env_type == "assistant"
                else environment.user_tools
            )
            observed = tools.__getattribute__(assertion.func_name)(
                **assertion.arguments
            )
            if observed != assertion.assert_value:
                return False
        return True

    return copy_context().run(replay)


def _is_noop_win(domain: str, task: Task, pristine_hash: str) -> bool:
    criteria = task.evaluation_criteria
    assert criteria is not None
    if RewardType.COMMUNICATE in criteria.reward_basis and criteria.communicate_info:
        return False
    if RewardType.NL_ASSERTION in criteria.reward_basis and criteria.nl_assertions:
        return False
    if RewardType.ACTION in criteria.reward_basis and criteria.actions:
        return False
    if domain == "telecom":
        return _telecom_assertions_hold_without_the_agent(task)
    return _writes_nothing(domain, task, pristine_hash)


def test_airline_db_loads() -> None:
    db = FlightDB.load(str(DOMAIN_DIR / "airline" / "db.json.gz"))
    assert db.flights
    assert db.users
    assert db.reservations


def test_retail_db_loads() -> None:
    db = RetailDB.load(str(DOMAIN_DIR / "retail" / "db.json.gz"))
    assert db.products
    assert db.users
    assert db.orders


def test_telecom_db_loads() -> None:
    tools = TelecomAgentTools(instance="TelecomDbLoadTest", store=Store())
    tools.initialize()
    assert tools.db.customers
    user_tools = TelecomUserTools(instance="TelecomUserDbLoadTest", store=Store())
    user_tools.initialize()
    assert user_tools.db.surroundings is not None


@pytest.mark.parametrize(
    ("domain", "read_dataset", "instance", "count"), BASE_SPLIT_COUNTS
)
def test_base_split_counts(
    domain: str, read_dataset: Callable[..., Any], instance: str, count: int
) -> None:
    dataset = read_dataset(instance, shuffle=False)
    assert len(dataset) == count
    for sample in dataset:
        assert Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria


@pytest.mark.parametrize(
    ("domain", "tasks_file", "expected"), REWARD_BASIS_DISTRIBUTION
)
def test_reward_basis_distribution(
    domain: str, tasks_file: str, expected: dict[tuple[str, ...], int]
) -> None:
    tasks = [
        Task.model_validate(record) for record in load_file(DOMAIN_DIR / tasks_file)
    ]
    observed = Counter(
        tuple(basis.value for basis in task.evaluation_criteria.reward_basis)
        for task in tasks
        if task.evaluation_criteria is not None
    )
    assert dict(observed) == expected


@pytest.mark.parametrize(("domain", "read_dataset", "instance", "count"), NOOP_BASELINE)
def test_noop_baseline(
    domain: str, read_dataset: Callable[..., Any], instance: str, count: int
) -> None:
    pristine_hash = ""
    if domain != "telecom":
        pristine_hash = get_expected_db(domain, []).db.get_hash()
    noop_wins = [
        sample.id
        for sample in read_dataset(instance, shuffle=False)
        if _is_noop_win(
            domain,
            Tau2MetaData.model_validate(sample.metadata).task,
            pristine_hash,
        )
    ]
    assert len(noop_wins) == count, f"{domain}: {noop_wins}"


def test_pristine_dbs_are_reproducible() -> None:
    airline = AirlineAgentTools(instance="AirlinePristine", store=Store())
    airline.initialize()
    retail = RetailAgentTools(instance="RetailPristine", store=Store())
    retail.initialize()
    assert airline.db.get_hash() == get_expected_db("airline", []).db.get_hash()
    assert retail.db.get_hash() == get_expected_db("retail", []).db.get_hash()

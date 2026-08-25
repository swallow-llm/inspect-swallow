from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.agent import as_solver

from inspect_swallow.tau2.airline.agents import get_user_agent as get_airline_user_agent
from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.airline.scorer import airline_scorer
from inspect_swallow.tau2.retail.agents import get_user_agent as get_retail_user_agent
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.retail.scorer import retail_scorer
from inspect_swallow.tau2.telecom.agents import get_user_agent as get_telecom_user_agent
from inspect_swallow.tau2.telecom.dataset import read_dataset as read_telecom_dataset
from inspect_swallow.tau2.telecom.scorer import telecom_scorer
from inspect_swallow.tau2.telecom.solver import telecom_initializer
from inspect_swallow.utils import load_eval_version

AIRLINE_VERSION = load_eval_version(Path(__file__).parent / "airline")
RETAIL_VERSION = load_eval_version(Path(__file__).parent / "retail")
TELECOM_VERSION = load_eval_version(Path(__file__).parent / "telecom")


@task
def tau2_airline(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
) -> Task:
    instance = "AirlineAgent"
    return Task(
        dataset=read_airline_dataset(
            instance, shuffle=shuffle, tasks_file_override=tasks_file_override
        ),
        solver=get_airline_user_agent(instance=instance, message_limit=message_limit),
        scorer=airline_scorer(),
        version=AIRLINE_VERSION.comparability_version,
        metadata=AIRLINE_VERSION.to_metadata(),
    )


@task
def tau2_retail(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
) -> Task:
    instance = "RetailAgent"
    return Task(
        dataset=read_retail_dataset(
            instance, shuffle=shuffle, tasks_file_override=tasks_file_override
        ),
        solver=get_retail_user_agent(instance=instance, message_limit=message_limit),
        scorer=retail_scorer(),
        version=RETAIL_VERSION.comparability_version,
        metadata=RETAIL_VERSION.to_metadata(),
    )


@task
def tau2_telecom(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
) -> Task:
    instance = "TelecomAgent"
    return Task(
        dataset=read_telecom_dataset(
            instance, shuffle=shuffle, tasks_file_override=tasks_file_override
        ),
        solver=[
            telecom_initializer(),
            as_solver(
                get_telecom_user_agent(instance=instance, message_limit=message_limit)
            ),
        ],
        scorer=telecom_scorer(),
        version=TELECOM_VERSION.comparability_version,
        metadata=TELECOM_VERSION.to_metadata(),
    )

from pathlib import Path
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.agent import as_solver

from inspect_swallow.j_tau.airline.agents import get_user_agent as get_airline_user_agent
from inspect_swallow.j_tau.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.j_tau.airline.scorer import airline_scorer
from inspect_swallow.j_tau.retail.agents import get_user_agent as get_retail_user_agent
from inspect_swallow.j_tau.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.j_tau.retail.scorer import retail_scorer
from inspect_swallow.j_tau.telecom.agents import get_user_agent
from inspect_swallow.j_tau.telecom.dataset import read_dataset
from inspect_swallow.j_tau.telecom.scorer import telecom_scorer
from inspect_swallow.j_tau.telecom.solver import telecom_initializer
from inspect_swallow.utils import load_eval_version

TELECOM_VERSION = load_eval_version(Path(__file__).parent / "telecom")
AIRLINE_VERSION = load_eval_version(Path(__file__).parent / "airline")
RETAIL_VERSION = load_eval_version(Path(__file__).parent / "retail")


@task
def j_tau_telecom(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
    assistant_json_instruction: Literal[
        "upstream", "tool_arguments", "none"
    ] = "upstream",
) -> Task:
    instance = "TelecomAgent"
    return Task(
        dataset=read_dataset(
            instance,
            shuffle=shuffle,
            tasks_file_override=tasks_file_override,
        ),
        solver=[
            telecom_initializer(),
            as_solver(
                get_user_agent(
                    instance=instance,
                    message_limit=message_limit,
                    assistant_json_instruction=assistant_json_instruction,
                ),
            ),
        ],
        scorer=telecom_scorer(),
        version=TELECOM_VERSION.comparability_version,
        metadata=TELECOM_VERSION.to_metadata(),
    )


@task
def j_tau_airline(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
    assistant_json_instruction: Literal[
        "upstream", "tool_arguments", "none"
    ] = "upstream",
) -> Task:
    instance = "AirlineAgent"
    return Task(
        dataset=read_airline_dataset(
            instance,
            shuffle=shuffle,
            tasks_file_override=tasks_file_override,
        ),
        solver=as_solver(
            get_airline_user_agent(
                instance=instance,
                message_limit=message_limit,
                assistant_json_instruction=assistant_json_instruction,
            ),
        ),
        scorer=airline_scorer(),
        version=AIRLINE_VERSION.comparability_version,
        metadata=AIRLINE_VERSION.to_metadata(),
    )


@task
def j_tau_retail(
    shuffle: bool = True,
    message_limit: int | None = None,
    tasks_file_override: str | None = None,
    assistant_json_instruction: Literal[
        "upstream", "tool_arguments", "none"
    ] = "upstream",
) -> Task:
    instance = "RetailAgent"
    return Task(
        dataset=read_retail_dataset(
            instance,
            shuffle=shuffle,
            tasks_file_override=tasks_file_override,
        ),
        solver=as_solver(
            get_retail_user_agent(
                instance=instance,
                message_limit=message_limit,
                assistant_json_instruction=assistant_json_instruction,
            ),
        ),
        scorer=retail_scorer(),
        version=RETAIL_VERSION.comparability_version,
        metadata=RETAIL_VERSION.to_metadata(),
    )

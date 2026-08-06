from pathlib import Path
from typing import Literal

from inspect_ai import Task, task
from inspect_ai.agent import as_solver

from inspect_swallow.j_tau_telecom.telecom.agents import get_user_agent
from inspect_swallow.j_tau_telecom.telecom.dataset import read_dataset
from inspect_swallow.j_tau_telecom.telecom.scorer import telecom_scorer
from inspect_swallow.j_tau_telecom.telecom.solver import telecom_initializer
from inspect_swallow.utils import load_eval_version

EVAL_VERSION = load_eval_version(Path(__file__).parent)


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
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )

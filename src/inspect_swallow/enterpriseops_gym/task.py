"""Inspect AI Task for EnterpriseOps-Gym v1.1 (CSM, HR, ITSM)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from inspect_ai import Task, task

from inspect_swallow.enterpriseops_gym.dataset import load_enterpriseops_dataset
from inspect_swallow.enterpriseops_gym.scorer import enterpriseops_scorer
from inspect_swallow.enterpriseops_gym.solver import enterpriseops_solver
from inspect_swallow.utils import load_eval_version

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)


@task
def enterpriseops_gym_v1_1(
    domains: Sequence[str] | str | None = None,
    compose_extensions: dict[str, Any] | None = None,
) -> Task:
    """EnterpriseOps-Gym v1.1 stateful enterprise operations benchmark.

    Usage:
        inspect eval inspect_swallow/enterpriseops_gym_v1_1 --sandbox daytona

    Arguments:
        domains: Domain subset to evaluate ("csm", "hr", "itsm"); defaults to all three domains.
        compose_extensions: Top-level x-* compose extensions (e.g. x-daytona) deep-merged into each sample's sandbox config.

    Returns:
        Configured Inspect AI Task with default turn_limit=100.
    """
    return Task(
        dataset=load_enterpriseops_dataset(
            domains=domains,
            compose_extensions=compose_extensions,
        ),
        solver=enterpriseops_solver(),
        scorer=enterpriseops_scorer(),
        turn_limit=100,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )

"""Inspect AI Task for the cais/swebenchpro Harbor package."""

from pathlib import Path
from typing import Any

from inspect_ai import Task, task
from inspect_ai.model import CompactionSummary

from inspect_swallow._harbor.converters import harbor_task_to_sample
from inspect_swallow._harbor.loader import disambiguate_sample_ids, load_hub_tasks
from inspect_swallow._harbor.scorer import harbor_scorer
from inspect_swallow.swebench_pro.solvers import (
    swe_bench_agent_with_inspect_tool_support,
)
from inspect_swallow.utils import load_eval_version

PACKAGE_NAME = "cais/swebenchpro"

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)


@task
def cais_swebenchpro(
    ref: str = "latest",
    dataset_task_names: list[str] | None = None,
    dataset_exclude_task_names: list[str] | None = None,
    n_tasks: int | None = None,
    overwrite_cache: bool = False,
    sandbox_env_name: str = "docker",
    override_cpus: int | None = None,
    override_memory_mb: int | None = None,
    override_gpus: int | None = None,
    compose_extensions: dict[str, Any] | None = None,
) -> Task:
    """SWE-bench Pro with anti-exploitation (git history isolation + GitHub network blocking).

    Slug: cais/swebenchpro

    Args:
        ref: Harbor ref to pin to (digest, revision number, tag, or ``latest``).
        dataset_task_names: Task names to include (supports glob patterns).
        dataset_exclude_task_names: Task names to exclude (supports glob patterns).
        n_tasks: Maximum number of tasks to include (applied after name filtering).
        overwrite_cache: Force re-download and overwrite cached tasks.
        sandbox_env_name: Sandbox environment name (default: ``docker``).
        override_cpus: Override the number of CPUs for the environment.
        override_memory_mb: Override the memory (in MB) for the environment.
        override_gpus: Override the number of GPUs for the environment.
        compose_extensions: Top-level compose extension fields (`x-*` keys),
            exactly as they would appear at the top level of a compose.yaml —
            e.g. ``{"x-daytona": {"auto_stop_interval": 60}}`` (see the
            inspect_sandboxes provider docs for available keys). Deep-merged
            over the generated sandbox config; caller values win. Providers
            ignore extension keys they don't recognize.

    Returns:
        Task: Configured Inspect AI task.
    """
    if compose_extensions:
        invalid_keys = [k for k in compose_extensions if not k.startswith("x-")]
        if invalid_keys:
            raise ValueError(
                "compose_extensions keys must be compose extension fields "
                f"(start with 'x-'): {invalid_keys}"
            )
    harbor_task_objects = load_hub_tasks(
        package_name=PACKAGE_NAME,
        package_ref=ref,
        dataset_task_names=dataset_task_names,
        dataset_exclude_task_names=dataset_exclude_task_names,
        n_tasks=n_tasks,
        overwrite_cache=overwrite_cache,
    )

    sample_ids = disambiguate_sample_ids(harbor_task_objects)
    samples = [
        harbor_task_to_sample(
            ht,
            sandbox_env_name=sandbox_env_name,
            override_cpus=override_cpus,
            override_memory_mb=override_memory_mb,
            override_gpus=override_gpus,
            compose_extensions=compose_extensions,
            sample_id=sid,
        )
        for ht, sid in zip(harbor_task_objects, sample_ids, strict=True)
    ]

    return Task(
        dataset=samples,
        solver=swe_bench_agent_with_inspect_tool_support(
            compaction=CompactionSummary(),
        ),
        scorer=harbor_scorer(),
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )


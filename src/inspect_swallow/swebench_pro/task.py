"""Inspect AI Task for the cais/swebenchpro Harbor package.

Duplicated and trimmed from inspect_harbor._harbor.task (v0.5.14) per
DEVELOPMENT_GUIDE.md: rather than depending on inspect_harbor, we vendor
the minimal code path we actually use (Harbor-hub package loading only —
the local-path/git-task/legacy-registry loading branches of the original
are dropped) so it can be customized (solver, sandbox resourcing) without
forking harbor or inspect_sandboxes. See PLAN.md for the full rationale.
"""

import hashlib
import math
import warnings
from collections import Counter
from pathlib import Path

from harbor.models.job.config import DatasetConfig
from harbor.models.task.task import Task as HarborTask
from harbor.tasks.client import TaskClient
from inspect_ai import Task, task
from inspect_ai._util._async import run_coroutine
from inspect_ai.agent import react
from inspect_ai.model import CompactionEdit
from inspect_ai.tool import bash, python, update_plan

from inspect_swallow.swebench_pro.converters import harbor_task_to_sample
from inspect_swallow.swebench_pro.scorer import harbor_scorer

PACKAGE_NAME = "cais/swebenchpro"

# Matches the default previously applied out-of-band by
# enable_daytona_sandbox_auto_stop.py in swallow-evaluation-agentic-private.
DEFAULT_AUTO_STOP_INTERVAL_MIN = 60

# cais/swebenchpro's anti-exploitation scoring step restores the original git
# history on top of the checked-out repo, which can exceed the task's own
# declared storage_mb (observed on gravitational/teleport, which declares
# 10GB but needs more). Applied when min_disk_gb isn't given explicitly.
DEFAULT_DISK_SAFETY_MULTIPLIER = 2.0
DEFAULT_FALLBACK_DISK_GB = 20


@task
def cais_swebenchpro(
    ref: str = "latest",
    dataset_task_names: list[str] | None = None,
    dataset_exclude_task_names: list[str] | None = None,
    n_tasks: int | None = None,
    overwrite_cache: bool = False,
    sandbox_env_name: str = "daytona",
    override_cpus: int | None = None,
    override_memory_mb: int | None = None,
    override_gpus: int | None = None,
    min_disk_gb: int | None = None,
    auto_stop_interval_min: int | None = DEFAULT_AUTO_STOP_INTERVAL_MIN,
) -> Task:
    """SWE-bench Pro with anti-exploitation (git history isolation + GitHub network blocking).

    Slug: cais/swebenchpro

    Args:
        ref: Harbor ref to pin to (digest, revision number, tag, or ``latest``).
        dataset_task_names: Task names to include (supports glob patterns).
        dataset_exclude_task_names: Task names to exclude (supports glob patterns).
        n_tasks: Maximum number of tasks to include (applied after name filtering).
        overwrite_cache: Force re-download and overwrite cached tasks.
        sandbox_env_name: Sandbox environment name (default: ``daytona``).
        override_cpus: Override the number of CPUs for the environment.
        override_memory_mb: Override the memory (in MB) for the environment.
        override_gpus: Override the number of GPUs for the environment.
        min_disk_gb: Fixed Daytona sandbox disk size (GiB) for every sample.
            `None` (default) derives it per-sample instead, from the task's
            declared `storage_mb` (`ceil(storage_mb / 1024 * 2.0)`, floored at
            20GB) — see `_target_disk_gb`. Set via `x-daytona.resources.disk`,
            a local addition to `vendor/inspect_sandboxes` (not upstream: the
            stock package never forwards disk size at all, so every Daytona
            sandbox silently gets Daytona's 3GiB default regardless of what
            the task requires — see PLAN.md). Only relevant for
            `sandbox_env_name="daytona"`.
        auto_stop_interval_min: Minutes of Daytona sandbox inactivity before
            it auto-stops. `inspect_sandboxes` disables this by default,
            which is how orphaned sandboxes have accumulated in the past.
            Only relevant for `sandbox_env_name="daytona"`.

    Returns:
        Task: Configured Inspect AI task.
    """
    harbor_task_objects = load_cais_swebenchpro_tasks(
        package_ref=ref,
        dataset_task_names=dataset_task_names,
        dataset_exclude_task_names=dataset_exclude_task_names,
        n_tasks=n_tasks,
        overwrite_cache=overwrite_cache,
    )

    sample_ids = _disambiguate_sample_ids(harbor_task_objects)
    samples = [
        harbor_task_to_sample(
            ht,
            sandbox_env_name=sandbox_env_name,
            override_cpus=override_cpus,
            override_memory_mb=override_memory_mb,
            override_gpus=override_gpus,
            auto_stop_interval_min=auto_stop_interval_min,
            disk_gb=_target_disk_gb(ht, min_disk_gb),
            sample_id=sid,
        )
        for ht, sid in zip(harbor_task_objects, sample_ids, strict=True)
    ]

    return Task(
        dataset=samples,
        solver=react(
            tools=[bash(timeout=300), python(timeout=300), update_plan()],
            compaction=CompactionEdit(),
        ),
        scorer=harbor_scorer(),
    )


def _target_disk_gb(harbor_task: HarborTask, min_disk_gb: int | None) -> int:
    """Daytona sandbox disk size (GiB) to request for this task."""
    if min_disk_gb is not None:
        return min_disk_gb
    storage_mb = harbor_task.config.environment.storage_mb
    if storage_mb:
        return max(
            DEFAULT_FALLBACK_DISK_GB,
            math.ceil(storage_mb / 1024 * DEFAULT_DISK_SAFETY_MULTIPLIER),
        )
    return DEFAULT_FALLBACK_DISK_GB


def load_cais_swebenchpro_tasks(
    package_ref: str = "latest",
    dataset_task_names: list[str] | None = None,
    dataset_exclude_task_names: list[str] | None = None,
    n_tasks: int | None = None,
    overwrite_cache: bool = False,
) -> list[HarborTask]:
    """Download and load cais/swebenchpro tasks from the Harbor hub."""
    dataset_config = DatasetConfig(
        name=PACKAGE_NAME,
        ref=package_ref,
        task_names=dataset_task_names,
        exclude_task_names=dataset_exclude_task_names,
        n_tasks=n_tasks,
        overwrite=overwrite_cache,
    )

    async def _resolve_and_download() -> list[Path]:
        task_configs = await dataset_config.get_task_configs()
        result = await TaskClient().download_tasks(
            task_ids=[tc.get_task_id() for tc in task_configs],
            overwrite=overwrite_cache,
        )
        return result.paths

    task_paths = run_coroutine(_resolve_and_download())
    return _build_harbor_tasks(task_paths)


def _disambiguate_sample_ids(harbor_tasks: list[HarborTask]) -> list[str]:
    """Return a unique ``Sample.id`` for each task."""
    name_counts = Counter(t.name for t in harbor_tasks)
    return [
        t.name
        if name_counts[t.name] == 1
        else f"{t.name}@{hashlib.sha256(str(t.task_dir).encode()).hexdigest()[:8]}"
        for t in harbor_tasks
    ]


def _build_harbor_tasks(task_paths: list[Path]) -> list[HarborTask]:
    """Construct ``HarborTask`` objects, validating unsupported task.toml shapes."""
    harbor_tasks = [HarborTask(task_dir=p) for p in task_paths]

    multi_step: list[str] = []
    windows: list[str] = []
    healthcheck: list[str] = []
    mcp_servers: list[str] = []
    skills_dir: list[str] = []

    for t in harbor_tasks:
        if t.has_steps:
            multi_step.append(t.name)
        env = t.config.environment
        if str(getattr(env.os, "value", env.os)).lower() == "windows":
            windows.append(t.name)
        if env.healthcheck is not None:
            healthcheck.append(t.name)
        if env.mcp_servers:
            mcp_servers.append(t.name)
        if env.skills_dir is not None:
            skills_dir.append(t.name)

    blocking: list[str] = []
    if multi_step:
        blocking.append(f"Multi-step tasks: {multi_step}")
    if windows:
        blocking.append(
            f"Windows containers (`[environment].os = 'windows'`): {windows}"
        )
    if blocking:
        raise NotImplementedError(
            "task.toml features not yet supported:\n  - " + "\n  - ".join(blocking)
        )

    degraded: list[str] = []
    if healthcheck:
        degraded.append(f"`[environment].healthcheck`: {healthcheck}")
    if mcp_servers:
        degraded.append(f"`[environment].mcp_servers`: {mcp_servers}")
    if skills_dir:
        degraded.append(f"`[environment].skills_dir`: {skills_dir}")
    if degraded:
        warnings.warn(
            "task.toml fields declared but not wired up (task will run with "
            "degraded fidelity):\n  - " + "\n  - ".join(degraded),
            UserWarning,
            stacklevel=2,
        )

    return harbor_tasks

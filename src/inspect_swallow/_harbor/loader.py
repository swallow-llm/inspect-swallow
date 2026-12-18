"""Load Harbor tasks from the Harbor hub.

Trimmed from inspect_harbor._harbor.task (v1.0.0, a628d1b) to the
hub-package path; the local-path/git-task/registry branches are dropped.
"""

import hashlib
import logging
from collections import Counter
from pathlib import Path

from inspect_ai._util._async import run_coroutine

from inspect_swallow._harbor.hub import (
    HubClient,
    HubTaskRef,
    download_hub_tasks,
    resolve_hub_dataset,
)
from inspect_swallow._harbor.local import filter_entries
from inspect_swallow._harbor.models import NetworkMode
from inspect_swallow._harbor.task_dir import HarborTask

logger = logging.getLogger(__name__)


def load_hub_tasks(
    package_name: str,
    package_ref: str = "latest",
    dataset_task_names: str | list[str] | None = None,
    dataset_exclude_task_names: str | list[str] | None = None,
    n_tasks: int | None = None,
    overwrite_cache: bool = False,
) -> list[HarborTask]:
    """Download and load the tasks of an ``org/name`` dataset on the Harbor hub.

    Args:
        package_name: Slug of a hub-published dataset in ``org/name`` form.
        package_ref: Harbor ref to pin to (digest, revision number, tag, or ``latest``).
        dataset_task_names: Task names to include (glob patterns; a single pattern or a list).
        dataset_exclude_task_names: Task names to exclude (glob patterns; a single pattern or a list).
        n_tasks: Maximum number of tasks to include (applied after name filtering).
        overwrite_cache: Force re-download and overwrite cached tasks.

    Returns:
        list[HarborTask]: Loaded tasks, in the hub's dataset order.
    """
    task_paths = _load_from_package(
        package_name,
        package_ref,
        _as_list(dataset_task_names),
        _as_list(dataset_exclude_task_names),
        n_tasks,
        overwrite_cache,
    )
    return _build_harbor_tasks(task_paths)


def disambiguate_sample_ids(harbor_tasks: list[HarborTask]) -> list[str]:
    """Return a unique ``Sample.id`` for each task."""
    name_counts = Counter(t.name for t in harbor_tasks)
    return [
        t.name
        if name_counts[t.name] == 1
        else f"{t.name}@{hashlib.sha256(str(t.task_dir).encode()).hexdigest()[:8]}"
        for t in harbor_tasks
    ]


def _build_harbor_tasks(task_paths: list[Path]) -> list[HarborTask]:
    """Construct ``HarborTask`` objects, validating unsupported task shapes."""
    harbor_tasks = [HarborTask(task_dir=p) for p in task_paths]

    multi_step: list[str] = []
    windows: list[str] = []
    prior_context: list[str] = []
    mcp_servers: list[str] = []
    skills_dir: list[str] = []
    allowlist: list[str] = []
    network_switch: list[str] = []

    for t in harbor_tasks:
        if t.has_steps:
            multi_step.append(t.name)
        if (t.task_dir / "trajectory.json").exists():
            prior_context.append(t.name)
        env = t.config.environment
        if str(getattr(env.os, "value", env.os)).lower() == "windows":
            windows.append(t.name)
        if env.mcp_servers:
            mcp_servers.append(t.name)
        if env.skills_dir is not None:
            skills_dir.append(t.name)
        agent_mode, verifier_mode = t.config.effective_network_modes()
        if (agent_mode is NetworkMode.NO_NETWORK) != (
            verifier_mode is NetworkMode.NO_NETWORK
        ):
            network_switch.append(
                f"{t.name} (agent={agent_mode.value}, verifier={verifier_mode.value})"
            )
        if NetworkMode.ALLOWLIST in (agent_mode, verifier_mode):
            allowlist.append(t.name)

    blocking: list[str] = []
    if multi_step:
        blocking.append(f"Multi-step tasks: {multi_step}")
    if windows:
        blocking.append(
            f"Windows containers (`[environment].os = 'windows'`): {windows}"
        )
    if prior_context:
        blocking.append(
            f"Prior-context tasks (trajectory.json beside instruction.md): {prior_context}"
        )
    if network_switch:
        blocking.append(
            "Tasks requiring a network policy change between agent and verifier "
            f"(unsupported in one container): {network_switch}"
        )
    if blocking:
        raise NotImplementedError(
            "Harbor task features not yet supported:\n  - " + "\n  - ".join(blocking)
        )

    degraded: list[str] = []
    if mcp_servers:
        degraded.append(f"`[environment].mcp_servers`: {mcp_servers}")
    if skills_dir:
        degraded.append(f"`[environment].skills_dir`: {skills_dir}")
    if allowlist:
        degraded.append(
            "Effective agent or verifier `network_mode = 'allowlist'` "
            "(egress allowlist cannot "
            f"be enforced in a plain compose project; treated as 'public'): {allowlist}"
        )
    if degraded:
        logger.warning(
            "task.toml fields declared but not wired up (task will run with "
            "degraded fidelity):\n  - %s",
            "\n  - ".join(degraded),
        )

    return harbor_tasks


def _as_list(value: str | list[str] | None) -> list[str] | None:
    """Accept a single pattern where a list of patterns is expected."""
    return [value] if isinstance(value, str) else value


def _load_from_package(
    package_name: str,
    package_ref: str,
    dataset_task_names: list[str] | None,
    dataset_exclude_task_names: list[str] | None,
    n_tasks: int | None,
    overwrite_cache: bool,
) -> list[Path]:
    """Load tasks from an ``org/name@ref`` dataset on the Harbor hub."""

    async def _resolve_and_download() -> list[Path]:
        slug = f"{package_name}@{package_ref}"
        client = HubClient()
        try:
            metadata = await resolve_hub_dataset(slug, client=client)
            if not metadata.task_refs:
                raise ValueError(f"Dataset {slug!r} has no tasks")
            refs: list[HubTaskRef] = filter_entries(
                metadata.task_refs,
                lambda t: t.slug,
                dataset_task_names,
                dataset_exclude_task_names,
                n_tasks,
            )
            paths = await download_hub_tasks(
                refs, overwrite=overwrite_cache, client=client
            )
            await client.record_dataset_download(metadata.dataset_version_id)
            return paths
        finally:
            await client.aclose()

    return run_coroutine(_resolve_and_download())

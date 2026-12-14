"""Inspect AI task for the DeepSWE v1.1 Harbor package."""

from pathlib import Path
from typing import Any

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import CompactionSummary
from inspect_ai.scorer import Scorer
from inspect_ai.tool import update_plan

from inspect_swallow._harbor.converters import harbor_task_to_sample
from inspect_swallow._harbor.loader import disambiguate_sample_ids, load_hub_tasks
from inspect_swallow._harbor.scorer import (
    PROXY_ENV_VARS,
    VerifierRunOptions,
    harbor_scorer,
)
from inspect_swallow.deep_swe.patches import filter_model_patch, patch_paths
from inspect_swallow.deep_swe.pytest_options import (
    python_verifier_env,
    transform_python_test_script,
)
from inspect_swallow.deep_swe.solvers import DEEPSWE_PROMPT, configure_git_identity
from inspect_swallow.swebench_pro.solvers import (
    swe_bench_agent_with_inspect_tool_support,
)
from inspect_swallow.utils import load_eval_version

PACKAGE_NAME = "datacurve/deep-swe-1-1"
DEFAULT_REF = (
    "sha256:5affcd534fd90ac85d202d4c63f8b35ddc942140afdd5d60014a21365440a2f5"
)
DEFAULT_MESSAGE_LIMIT = 750
DEFAULT_WORKING_LIMIT = 10800

TASK_DIR = Path(__file__).parent
EVAL_VERSION = load_eval_version(TASK_DIR)


def _compose_extensions_with_daytona_defaults(
    compose_extensions: dict[str, Any] | None,
) -> dict[str, Any]:
    extensions = dict(compose_extensions or {})
    invalid_keys = [key for key in extensions if not key.startswith("x-")]
    if invalid_keys:
        raise ValueError(
            "compose_extensions keys must be compose extension fields "
            f"(start with 'x-'): {invalid_keys}"
        )

    daytona = extensions.get("x-daytona", {})
    if not isinstance(daytona, dict):
        raise ValueError("compose_extensions['x-daytona'] must be a mapping")
    extensions["x-daytona"] = {
        "ephemeral": True,
        "auto_stop_interval": 120,
        **daytona,
    }
    return extensions


def _runs_pytest(test_script: str) -> bool:
    return any(
        "pytest" in line or "PYTEST_ADDOPTS" in line
        for line in test_script.splitlines()
        if not line.lstrip().startswith("#")
    )


def _deepswe_samples(
    *,
    ref: str,
    dataset_task_names: list[str] | None,
    dataset_exclude_task_names: list[str] | None,
    n_tasks: int | None,
    overwrite_cache: bool,
    sandbox_env_name: str,
    override_cpus: int | None,
    override_memory_mb: int | None,
    override_gpus: int | None,
    compose_extensions: dict[str, Any] | None,
) -> list[Sample]:
    extensions = _compose_extensions_with_daytona_defaults(compose_extensions)
    harbor_tasks = load_hub_tasks(
        package_name=PACKAGE_NAME,
        package_ref=ref,
        dataset_task_names=dataset_task_names,
        dataset_exclude_task_names=dataset_exclude_task_names,
        n_tasks=n_tasks,
        overwrite_cache=overwrite_cache,
    )
    sample_ids = disambiguate_sample_ids(harbor_tasks)
    samples = []
    for harbor_task, sample_id in zip(harbor_tasks, sample_ids, strict=True):
        sample = harbor_task_to_sample(
            harbor_task,
            sandbox_env_name=sandbox_env_name,
            override_cpus=override_cpus,
            override_memory_mb=override_memory_mb,
            override_gpus=override_gpus,
            compose_extensions=extensions,
            sample_id=sample_id,
        )
        test_patch = harbor_task.paths.tests_dir / "test.patch"
        solution_patch = harbor_task.paths.solution_dir / "solution.patch"
        if override_cpus is not None:
            sample.metadata["sandbox_cpus"] = override_cpus
        sample.metadata["patch_filter_context"] = {
            "runs_pytest": _runs_pytest(harbor_task.paths.test_path.read_text()),
            "test_patch_paths": patch_paths(test_patch.read_bytes()),
            "protected_paths": patch_paths(solution_patch.read_bytes()),
        }
        samples.append(sample)
    return samples


def _deepswe_scorer() -> Scorer:
    return harbor_scorer(
        patch_filter=filter_model_patch,
        verifier_script_transform=transform_python_test_script,
        verifier_env_transform=python_verifier_env,
        raise_on_negative_reward=True,
        # Keep large verifier logs out of the exec result. Daytona-specific
        # workarounds, harmless elsewhere: drop the injected
        # HTTP(S)_PROXY (verifiers run without network), lift the 1024 soft
        # open-file limit, poll instead of one long blocking exec, and cap
        # GOMAXPROCS at the task's CPUs as Docker's CPU quota would.
        verifier_run_options=VerifierRunOptions(
            output_to_file=True,
            unset_env=PROXY_ENV_VARS,
            raise_open_file_limit=True,
            poll_interval_sec=10,
            gomaxprocs_from_cpus=True,
        ),
    )


@task
def deepswe_v1_1(
    ref: str = DEFAULT_REF,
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
    """Run the pinned DeepSWE v1.1 Harbor dataset with Inspect AI.

    ``compose_extensions`` overrides the Daytona defaults while preserving
    the task-declared CPU, memory, disk, and build timeout settings.
    """
    samples = _deepswe_samples(
        ref=ref,
        dataset_task_names=dataset_task_names,
        dataset_exclude_task_names=dataset_exclude_task_names,
        n_tasks=n_tasks,
        overwrite_cache=overwrite_cache,
        sandbox_env_name=sandbox_env_name,
        override_cpus=override_cpus,
        override_memory_mb=override_memory_mb,
        override_gpus=override_gpus,
        compose_extensions=compose_extensions,
    )
    return Task(
        dataset=samples,
        setup=configure_git_identity(),
        solver=swe_bench_agent_with_inspect_tool_support(
            compaction=CompactionSummary(),
            prompt=DEEPSWE_PROMPT,
            extra_tools=[update_plan()],
        ),
        scorer=_deepswe_scorer(),
        message_limit=DEFAULT_MESSAGE_LIMIT,
        working_limit=DEFAULT_WORKING_LIMIT,
        version=EVAL_VERSION.comparability_version,
        metadata=EVAL_VERSION.to_metadata(),
    )

"""Scorer for Harbor tasks in Inspect AI."""

import asyncio
import json
import logging
import math
import shlex
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from inspect_ai.scorer import Score, Scorer, Target, accuracy, scorer, stderr
from inspect_ai.solver import TaskState
from inspect_ai.util import ExecResult, sandbox

from inspect_swallow._harbor.converters import _user_to_str
from inspect_swallow._harbor.models import MAIN_SERVICE_NAME, TaskConfig
from inspect_swallow._harbor.paths import EnvironmentPaths
from inspect_swallow._harbor.sandbox_utils import (
    cleanup_sandbox_directories,
    cleanup_sandbox_env_vars,
    copy_directory_to_sandbox,
    resolve_env_vars,
)

logger = logging.getLogger(__name__)

# ``TEST_DIR`` is a Terminal-Bench convention some verifier scripts rely on.
_DEFAULT_VERIFIER_ENV: dict[str, str] = {
    "TEST_DIR": str(EnvironmentPaths().tests_dir),
}

PatchFilter = Callable[[bytes, dict[str, Any]], tuple[bytes, list[dict[str, str]]]]
ScriptTransform = Callable[[bytes, dict[str, Any]], bytes | None]
VerifierEnvTransform = Callable[[dict[str, Any], dict[str, str]], dict[str, str]]

_MODEL_PATCH_PATH = "/logs/artifacts/model.patch"

# With ``output_to_file``, the verifier's combined output goes to a file, as in
# Harbor, instead of the exec result: Inspect rejects exec output over 10 MiB,
# and some verifiers (e.g. DeepSWE's Go suites) print the full test log.
_VERIFIER_OUTPUT_PATH = "/logs/verifier/test-stdout.txt"
# Only the tail reaches Score.explanation; graders print their summary last.
_VERIFIER_OUTPUT_TAIL_BYTES = 2 * 1024 * 1024

# Proxy variables that sandbox providers may inject (e.g. Daytona). Test suites
# that read them (HTTPX's proxy tests) fail when they leak into the verifier.
PROXY_ENV_VARS: tuple[str, ...] = tuple(
    name
    for base in ("http_proxy", "https_proxy", "all_proxy", "ftp_proxy", "no_proxy")
    for name in (base, base.upper())
)


@dataclass(frozen=True)
class VerifierRunOptions:
    """How the verifier command is launched; the defaults keep the old behavior.

    Attributes:
        output_to_file: Send the verifier's combined output to
            ``/logs/verifier/test-stdout.txt`` and keep only its tail.
        unset_env: Variables removed from the verifier's environment.
        raise_open_file_limit: Raise the soft open-file limit to the hard
            limit. Daytona execs start with a soft limit of 1024, which MongoDB
            exhausts (Docker, which Harbor uses, starts much higher).
        poll_interval_sec: When set, start the verifier in the background and
            poll for its exit status with short execs. Daytona sometimes never
            answers a long blocking exec even after the command has exited.
            Requires ``output_to_file``.
        gomaxprocs_from_cpus: Default ``GOMAXPROCS`` to the task's CPU count.
            Under Docker's CPU quota Go picks this itself; Daytona shows no
            quota, so Go (and ``go test -parallel``) assumes every host CPU.
            A ``GOMAXPROCS`` already in the verifier environment wins.
        gomaxprocs: The resolved value; set per sample by the scorer.
    """

    output_to_file: bool = False
    unset_env: tuple[str, ...] = ()
    raise_open_file_limit: bool = False
    poll_interval_sec: float | None = None
    gomaxprocs_from_cpus: bool = False
    gomaxprocs: int | None = None

    def __post_init__(self) -> None:
        if self.poll_interval_sec is not None and not self.output_to_file:
            raise ValueError("poll_interval_sec requires output_to_file")


class CopyTestsDirError(Exception):
    """Raised when failing to copy the tests directory to the sandbox."""


class VerifierOutputParseError(Exception):
    """Raised when parsing rewards from output files (text or JSON) fails."""


class RewardFileNotFoundError(FileNotFoundError):
    """Raised when neither a text nor JSON reward file exists at expected locations."""


class RewardFileEmptyError(Exception):
    """Raised when a reward file exists but contains no data."""


@dataclass(frozen=True)
class _PatchOutcome:
    """Result of preparing ``model.patch`` for the verifier."""

    raw: bytes
    excluded: list[dict[str, str]]
    status: str


@scorer(metrics=[accuracy(), stderr()])
def harbor_scorer(
    default_verifier_timeout_sec: int = 600,
    patch_filter: PatchFilter | None = None,
    verifier_script_transform: ScriptTransform | None = None,
    verifier_env_transform: VerifierEnvTransform | None = None,
    raise_on_negative_reward: bool = False,
    compare_unmodified: bool = False,
    verifier_run_options: VerifierRunOptions | None = None,
) -> Scorer:
    """Scorer for Harbor tasks.

    Copies test files to the sandbox at scoring time (after agent submission),
    runs the test script, reads the reward file to determine the score, and
    cleans up scoring files to ensure a clean state for subsequent attempts.

    Args:
        default_verifier_timeout_sec: Default timeout if not in metadata. Defaults to 600s.
        patch_filter: ``(model_patch, sample_metadata) -> (patch, excluded)``
            to process the collected patch.
        verifier_script_transform: ``(script, sample_metadata) -> script | None``
            to modify the copied test script; ``None`` means "not applicable".
        verifier_env_transform: ``(sample_metadata, env) -> env`` returning the
            verifier environment to use (must not mutate ``env``).
        raise_on_negative_reward: Treat a negative reward as a grading error.
        compare_unmodified: Temporary DeepSWE comparison, removable after measurement.
        verifier_run_options: How the verifier command is launched.

    Returns:
        Scorer that copies tests, runs them, returns the score, and cleans up.
    """

    run_options = verifier_run_options or VerifierRunOptions()

    async def score(state: TaskState, target: Target) -> Score:  # noqa: ARG001
        metadata = state.metadata
        sample_run_options = _resolve_run_options(run_options, metadata)
        tests_dir, test_path = _test_locations(metadata)
        verifier_timeout_sec = int(
            metadata.get("verifier_timeout_sec", default_verifier_timeout_sec)
        )
        container_test_path = await _stage_tests(tests_dir, test_path)

        harbor_config = metadata.get("harbor_config")
        await _prepare_log_dirs()
        if harbor_config:
            await _run_verifier_collect(harbor_config)

        verifier_env, adjusted_env = _verifier_envs(metadata, verifier_env_transform)
        verifier_user = metadata.get("verifier_user")
        script_status = await _rewrite_script(
            verifier_script_transform, test_path, container_test_path, metadata
        )
        patch = (
            await _prepare_patch(patch_filter, metadata, _workdir(harbor_config))
            if patch_filter is not None
            else None
        )

        # Exec the script directly, as Harbor's verifier does, so its shebang
        # picks the interpreter. Harbor chmods as root; we only switch user when
        # the task sets [verifier].user, because on some Inspect sandbox
        # providers a user switch needs sudo or su in the image, and a task
        # without a verifier user never needed either. A script that still is
        # not executable runs under bash, as it always did here.
        result, reward_value, reward_dict = await _run_verifier(
            container_test_path,
            verifier_timeout_sec,
            adjusted_env,
            verifier_user,
            sample_run_options,
        )
        if raise_on_negative_reward and reward_value < 0:
            raise RuntimeError(f"Verifier infrastructure failure: {reward_value}")
        passed = reward_value > 0

        score_metadata: dict[str, Any] = {}
        if reward_dict:
            score_metadata["reward_dict"] = reward_dict
        if patch is not None:
            score_metadata["patch_filter"] = {
                "status": patch.status,
                "excluded_files": patch.excluded,
            }
        if script_status is not None:
            score_metadata["verifier_script_transform"] = {"status": script_status}
        if compare_unmodified:
            score_metadata["unmodified_grade"] = await _compare_unmodified(
                patch=patch,
                env_changed=adjusted_env != verifier_env,
                script_status=script_status,
                harbor_config=harbor_config,
                tests_dir=tests_dir,
                container_test_path=container_test_path,
                verifier_timeout_sec=verifier_timeout_sec,
                verifier_user=verifier_user,
                original_env=verifier_env,
                run_options=sample_run_options,
            )

        score_result = Score(
            value=reward_value,
            answer="PASS" if passed else "FAIL",
            explanation=(
                f"Test exit code: {result.returncode}\n\n"
                f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
            ),
            metadata=score_metadata or None,
        )

        await cleanup_sandbox_directories(
            "/tests", "/logs/verifier", "/logs/artifacts"
        )
        await cleanup_sandbox_env_vars(list(adjusted_env.keys()))

        return score_result

    return score


def _test_locations(metadata: dict[str, Any]) -> tuple[Path, Path]:
    tests_dir = metadata.get("tests_dir")
    test_path = metadata.get("test_path")
    if not tests_dir:
        raise CopyTestsDirError("tests_dir not found in metadata")
    if not test_path:
        raise CopyTestsDirError("test_path not found in metadata")
    return Path(tests_dir), Path(test_path)


async def _stage_tests(tests_dir: Path, test_path: Path) -> str:
    """Copy the tests into the sandbox; return the script's path inside it."""
    if not tests_dir.exists():
        raise CopyTestsDirError(f"Tests directory not found: {tests_dir}")
    try:
        await copy_directory_to_sandbox(tests_dir, "/tests")
    except Exception as e:
        raise CopyTestsDirError(f"Failed to copy tests to sandbox: {e}") from e
    try:
        relative_test_path = test_path.relative_to(tests_dir)
    except ValueError as e:
        raise CopyTestsDirError(
            f"Test path {test_path} is not relative to tests directory {tests_dir}"
        ) from e
    return f"/tests/{relative_test_path}".replace("\\", "/")


async def _prepare_log_dirs() -> None:
    """Create Harbor's standard log directories.

    Harbor bind-mounts /logs/artifacts and chmods it world-writable so collect
    hooks running as a non-root user can write there; mirror that here.
    """
    await sandbox().exec(["mkdir", "-p", "/logs/agent"])
    await sandbox().exec(["mkdir", "-p", "/logs/verifier"])
    await sandbox().exec(
        ["sh", "-c", "mkdir -p /logs/artifacts && chmod 0777 /logs/artifacts"]
    )


def _verifier_envs(
    metadata: dict[str, Any], transform: VerifierEnvTransform | None
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the task's verifier env and the one actually used."""
    raw = metadata.get("verifier_env", {})
    original = {**_DEFAULT_VERIFIER_ENV, **(resolve_env_vars(raw) if raw else {})}
    adjusted = transform(metadata, original) if transform else original
    return original, adjusted


async def _rewrite_script(
    transform: ScriptTransform | None,
    test_path: Path,
    container_test_path: str,
    metadata: dict[str, Any],
) -> str | None:
    """Apply ``transform`` to the test script; None if not applicable."""
    if transform is None:
        return None
    original = test_path.read_bytes()
    adjusted = transform(original, metadata)
    if adjusted is None:
        return None
    if adjusted == original:
        return "unchanged"
    await sandbox().write_file(container_test_path, adjusted)
    return "rewritten"


def _workdir(harbor_config: dict[str, Any] | None) -> str:
    """The task's working directory (``/app`` unless the task sets one)."""
    if harbor_config:
        try:
            workdir = TaskConfig.from_metadata(harbor_config).environment.workdir
        except ValueError:
            workdir = None
        if workdir:
            return workdir
    return "/app"


async def _prepare_patch(
    patch_filter: PatchFilter, metadata: dict[str, Any], workdir: str
) -> _PatchOutcome:
    """Run ``patch_filter`` on ``model.patch`` and write back the result.

    A patch that does not apply to begin with is a normal grader failure and
    is left untouched. If the filter breaks a patch that did apply, the sample
    fails instead of being graded on a corrupted patch.
    """
    try:
        raw = await sandbox().read_file(_MODEL_PATCH_PATH, text=False)
        status = "unchanged"
    except FileNotFoundError:
        raw = b""
        status = "missing_original_patch"

    raw_applies: bool | None = None

    async def original_applies() -> bool:
        nonlocal raw_applies
        if raw_applies is None:
            raw_applies = await _patch_applies(raw, workdir)
        return raw_applies

    try:
        processed, excluded = patch_filter(raw, metadata)
    except ValueError:
        if await original_applies():
            raise
        return _PatchOutcome(raw, [], "invalid_original_patch")
    if processed == raw:
        return _PatchOutcome(raw, excluded, status)
    if not await original_applies():
        return _PatchOutcome(raw, [], "invalid_original_patch")
    if not await _patch_applies(processed, workdir):
        raise RuntimeError("patch_filter made a valid model.patch invalid")
    await sandbox().write_file(_MODEL_PATCH_PATH, processed)
    return _PatchOutcome(raw, excluded, "filtered")


async def _compare_unmodified(
    *,
    patch: _PatchOutcome | None,
    env_changed: bool,
    script_status: str | None,
    harbor_config: dict[str, Any] | None,
    **grade_kwargs: Any,
) -> dict[str, Any]:
    """Temporary comparison grade; remove together with ``compare_unmodified``."""
    if patch is None or patch.status == "missing_original_patch":
        reason = "model.patch missing"
    elif not (patch.excluded or env_changed or script_status == "rewritten"):
        reason = "no patch removal or Python verifier setting"
    else:
        try:
            return await _grade_unmodified(
                raw_patch=patch.raw, harbor_config=harbor_config, **grade_kwargs
            )
        except Exception as exc:
            return {"status": "error", "message": str(exc)}
    return {"status": "skipped", "reason": reason}


def _resolve_run_options(
    options: VerifierRunOptions, metadata: dict[str, Any]
) -> VerifierRunOptions:
    """Fill in per-sample values, such as GOMAXPROCS from the task's CPUs.

    ``metadata["sandbox_cpus"]`` (set when CPUs were overridden) wins over the
    task's ``[environment].cpus``.
    """
    if not options.gomaxprocs_from_cpus:
        return options
    cpus = metadata.get("sandbox_cpus")
    if cpus is None:
        harbor_config = metadata.get("harbor_config") or {}
        cpus = (harbor_config.get("environment") or {}).get("cpus")
    if isinstance(cpus, (int, float)) and cpus >= 1:
        return replace(options, gomaxprocs=max(1, int(cpus)))
    return options


async def _grade_unmodified(
    *,
    raw_patch: bytes,
    harbor_config: dict[str, Any] | None,
    tests_dir: Path,
    container_test_path: str,
    verifier_timeout_sec: int,
    verifier_user: str | None,
    original_env: dict[str, str],
    run_options: VerifierRunOptions | None = None,
) -> dict[str, Any]:
    """Grade the original patch once after restoring the verifier inputs."""
    if harbor_config is None:
        raise RuntimeError("harbor_config is required for comparison")
    task_config = TaskConfig.from_metadata(harbor_config)
    base_commit = task_config.metadata["base_commit_hash"]
    workdir = task_config.environment.workdir or "/app"
    reset = await sandbox().exec(
        [
            "bash",
            "-c",
            f"git checkout -f {shlex.quote(str(base_commit))} && git clean -fd",
        ],
        cwd=workdir,
        timeout=60,
    )
    if reset.returncode != 0:
        raise RuntimeError(f"Cannot reset repo for comparison: {reset.stderr}")
    cleared = await sandbox().exec(
        [
            "sh",
            "-c",
            "rm -rf /logs/verifier /logs/artifacts /tests && "
            "mkdir -p /logs/verifier /logs/artifacts && chmod 0777 /logs/artifacts",
        ]
    )
    if cleared.returncode != 0:
        raise RuntimeError(f"Cannot reset verifier files: {cleared.stderr}")
    await copy_directory_to_sandbox(tests_dir, "/tests")
    await sandbox().write_file(_MODEL_PATCH_PATH, raw_patch)
    result, reward, reward_dict = await _run_verifier(
        container_test_path,
        verifier_timeout_sec,
        original_env,
        verifier_user,
        run_options,
    )
    if reward < 0:
        raise RuntimeError(f"Verifier infrastructure failure: {reward}")
    return {
        "status": "scored",
        "reward": reward,
        "reward_dict": reward_dict,
        "exit_code": result.returncode,
    }


async def _patch_applies(patch: bytes, workdir: str) -> bool:
    if not patch.strip():
        return True
    # The verifier applies patches over the base tree after collect resets it.
    await sandbox().write_file("/logs/artifacts/patch-check.patch", patch)
    result = await sandbox().exec(
        [
            "git",
            "apply",
            "--check",
            "--whitespace=nowarn",
            "/logs/artifacts/patch-check.patch",
        ],
        cwd=workdir,
    )
    return result.returncode == 0


async def _run_verifier(
    container_test_path: str,
    timeout: int,
    verifier_env: dict[str, str],
    verifier_user: str | None,
    run_options: VerifierRunOptions | None = None,
) -> tuple[ExecResult[str], float, dict[str, Any] | None]:
    options = run_options or VerifierRunOptions()
    script = shlex.quote(container_test_path)
    run = f"if [ -x {script} ]; then {script}; else bash {script}; fi"
    if verifier_user is None:
        command = f"chmod +x {script} 2>/dev/null; {run}"
    else:
        await sandbox().exec(["chmod", "+x", container_test_path], user="root")
        command = run
    if options.unset_env:
        names = " ".join(shlex.quote(name) for name in options.unset_env)
        command = f"unset {names}; {command}"
    if options.raise_open_file_limit:
        command = f'ulimit -n "$(ulimit -Hn)" 2>/dev/null; {command}'
    if options.gomaxprocs is not None:
        command = (
            f': "${{GOMAXPROCS:={int(options.gomaxprocs)}}}"; '
            f"export GOMAXPROCS; {command}"
        )
    if not options.output_to_file:
        result = await sandbox().exec(
            ["sh", "-c", command], timeout=timeout, env=verifier_env, user=verifier_user
        )
        reward_value, reward_dict = await _parse_reward_file(result.returncode)
        return result, reward_value, reward_dict

    output_path = shlex.quote(_VERIFIER_OUTPUT_PATH)
    command = f"{{ {command}; }} > {output_path} 2>&1"
    if options.poll_interval_sec is None:
        exec_result = await sandbox().exec(
            ["sh", "-c", command], timeout=timeout, env=verifier_env, user=verifier_user
        )
        returncode, stderr = exec_result.returncode, exec_result.stderr
    else:
        returncode = await _exec_polling(
            command, timeout, verifier_env, verifier_user, options.poll_interval_sec
        )
        stderr = ""
    output = await _read_verifier_output()
    result = ExecResult(
        success=returncode == 0,
        returncode=returncode,
        stdout=output,
        stderr=stderr,
    )
    reward_value, reward_dict = await _parse_reward_file(result.returncode)
    return result, reward_value, reward_dict


async def _exec_polling(
    command: str,
    timeout: int,
    env: dict[str, str],
    user: str | None,
    poll_interval_sec: float,
) -> int:
    """Run ``command`` in the background and poll until it writes its exit code.

    The command runs in its own process group so a timeout can stop the whole
    group. Raises ``TimeoutError`` like a
    timed-out ``exec`` does.
    """
    run_dir = f"/tmp/inspect-verifier-{uuid.uuid4().hex}"
    exit_file = f"{run_dir}/exit"
    pid_file = f"{run_dir}/pid"
    body = (
        f"{command}; code=$?; echo $code > {exit_file}.tmp "
        f"&& mv {exit_file}.tmp {exit_file}"
    )
    launch = (
        f"mkdir -p {run_dir} && "
        # Own process group either way: setsid, else job control (set -m).
        "if command -v setsid >/dev/null 2>&1; then s=setsid; else s=; set -m; fi; "
        f"$s sh -c {shlex.quote(body)} </dev/null >/dev/null 2>&1 & "
        f"echo $! > {pid_file}"
    )
    started = await sandbox().exec(
        ["sh", "-c", launch], timeout=60, env=env, user=user
    )
    if started.returncode != 0:
        raise RuntimeError(f"Cannot start verifier: {started.stderr}")

    deadline = time.monotonic() + timeout
    failures = 0
    while True:
        await asyncio.sleep(poll_interval_sec)
        try:
            check = await sandbox().exec(
                ["sh", "-c", f"cat {exit_file} 2>/dev/null || true"],
                timeout=60,
                user=user,
            )
            failures = 0
        except Exception:
            # A dropped poll is harmless; the verifier keeps running.
            failures += 1
            if failures >= 5:
                raise
            continue
        code = check.stdout.strip()
        if code:
            await sandbox().exec(["rm", "-rf", run_dir], timeout=60, user=user)
            return int(code)
        if time.monotonic() > deadline:
            await sandbox().exec(
                [
                    "sh",
                    "-c",
                    f"p=$(cat {pid_file}); kill -TERM -$p 2>/dev/null || "
                    "kill -TERM $p 2>/dev/null; sleep 5; "
                    "kill -KILL -$p 2>/dev/null || kill -KILL $p 2>/dev/null; true",
                ],
                timeout=60,
                user=user,
            )
            raise TimeoutError(f"Verifier did not finish within {timeout} seconds")


async def _read_verifier_output() -> str:
    """Return the tail of the verifier output file, noting any truncation."""
    path = shlex.quote(_VERIFIER_OUTPUT_PATH)
    limit = _VERIFIER_OUTPUT_TAIL_BYTES
    result = await sandbox().exec(
        [
            "sh",
            "-c",
            f"[ -f {path} ] || exit 0; size=$(wc -c < {path}); "
            f'if [ "$size" -gt {limit} ]; then '
            f'echo "[output truncated: showing last {limit} of $size bytes]"; fi; '
            f"tail -c {limit} {path}",
        ]
    )
    return result.stdout


async def _run_verifier_collect(harbor_config: dict[str, Any]) -> None:
    """Run ``[[verifier.collect]]`` hooks, then reset the repo in separate mode.

    Mirrors Harbor: hooks run in the main service after the agent phase and are
    best-effort (failures are logged, scoring continues). In ``separate``
    verifier mode Harbor then verifies in a fresh container at the base commit;
    everything here shares the agent's container, so we approximate that with
    ``git checkout -f <base_commit_hash> && git clean -fd``. Without it, graders
    such as DeepSWE's fail to apply ``model.patch`` over files the agent created.
    Limits: build-time edits to tracked files survive only if the agent committed
    them, and a multi-attempt solver sees the reset tree on its next attempt.
    """
    try:
        task_cfg = TaskConfig.from_metadata(harbor_config)
    except ValueError as exc:  # pydantic.ValidationError
        logger.warning(
            "Skipping verifier.collect hooks: harbor_config failed validation: %s",
            exc,
        )
        return

    # None -> the container's WORKDIR, matching Harbor's exec default.
    workdir = task_cfg.environment.workdir

    for step in task_cfg.verifier.collect:
        # ``sandbox()`` only addresses the default (main) compose service, so
        # hooks targeting a sidecar can't be honored here.
        if step.service != MAIN_SERVICE_NAME:
            logger.warning(
                "Skipping verifier.collect hook targeting non-main service %r: %r",
                step.service,
                step.command,
            )
            continue

        # Harbor runs collect hooks as ``hook.user`` (falling back to the
        # container's default user), not the agent user.
        try:
            result = await sandbox().exec(
                ["bash", "-c", step.command],
                timeout=int(step.timeout_sec),
                user=_user_to_str(step.user),
                cwd=workdir,
            )
        except Exception as exc:
            # e.g. TimeoutError raised by the sandbox when the hook overruns
            logger.warning(
                "verifier.collect hook failed to run (%s): %r", exc, step.command
            )
            continue
        if result.returncode != 0:
            logger.warning(
                "verifier.collect hook exited %d: %r\nstdout:\n%s\nstderr:\n%s",
                result.returncode,
                step.command,
                result.stdout,
                result.stderr,
            )

    # Only reset in separate mode; in shared mode Harbor verifies against the
    # agent's environment, so wiping its work would grade the pristine base.
    if not task_cfg.verifier_runs_separately():
        return

    base_commit = task_cfg.metadata.get("base_commit_hash")
    if not base_commit:
        return

    # The agent may have committed as a non-root user, so mark the repo safe to
    # avoid git's "dubious ownership" error when resetting as the default user.
    reset_cmd = (
        f"cd {shlex.quote(workdir or '/app')} && "
        "git config --global --add safe.directory '*' && "
        f"git checkout -f {shlex.quote(str(base_commit))} && git clean -fd"
    )
    try:
        result = await sandbox().exec(["bash", "-c", reset_cmd], timeout=60)
    except Exception as exc:
        logger.warning(
            "repo reset to base commit %r failed to run: %s", base_commit, exc
        )
        return
    if result.returncode != 0:
        logger.warning(
            "repo reset to base commit %r exited %d\nstdout:\n%s\nstderr:\n%s",
            base_commit,
            result.returncode,
            result.stdout,
            result.stderr,
        )


async def _parse_reward_file(exit_code: int) -> tuple[float, dict[str, Any] | None]:
    """Parse the reward from ``reward.json`` or, failing that, ``reward.txt``.

    Like Harbor, ``reward.json`` takes precedence when both exist.

    Args:
        exit_code: Test script exit code, for the not-found message.

    Returns:
        Tuple of (reward value as float, reward dict if from JSON else None).

    Raises:
        RewardFileEmptyError: When a reward file exists but is empty.
        VerifierOutputParseError: When a reward file cannot be parsed, or holds
            a non-numeric or non-finite value.
        RewardFileNotFoundError: When neither reward file exists.
    """
    reward_text_path = str(EnvironmentPaths().reward_text_path)
    reward_json_path = str(EnvironmentPaths().reward_json_path)

    try:
        reward_json_content = await sandbox().read_file(reward_json_path)
    except FileNotFoundError:
        reward_json_content = None
    if reward_json_content is not None:
        if not reward_json_content.strip():
            raise RewardFileEmptyError(f"Reward file is empty: {reward_json_path}")
        try:
            reward_dict = json.loads(reward_json_content)
        except json.JSONDecodeError as e:
            raise VerifierOutputParseError(
                f"Failed to parse reward.json: {reward_json_content[:100]}"
            ) from e
        if not isinstance(reward_dict, dict) or not reward_dict:
            raise VerifierOutputParseError(
                f"Reward JSON is not a valid dict or is empty: {reward_json_content[:100]}"
            )
        # Like Harbor, require real finite numbers: json.loads accepts
        # NaN/Infinity tokens and overflows like 1e309.
        for key, value in reward_dict.items():
            if not isinstance(value, (int, float)) or (
                isinstance(value, float) and not math.isfinite(value)
            ):
                raise VerifierOutputParseError(
                    f"Non-numeric or non-finite reward {value!r} for {key!r} in reward.json"
                )
        value = (
            reward_dict["reward"]
            if "reward" in reward_dict
            else next(iter(reward_dict.values()))
        )
        return float(value), reward_dict

    try:
        reward_content = await sandbox().read_file(reward_text_path)
    except FileNotFoundError as e:
        raise RewardFileNotFoundError(
            f"No reward file found at {reward_json_path} or {reward_text_path}. "
            f"Test script exit code was {exit_code}."
        ) from e
    if not reward_content.strip():
        raise RewardFileEmptyError(f"Reward file is empty: {reward_text_path}")
    try:
        value = float(reward_content.strip())
    except (ValueError, TypeError) as e:
        raise VerifierOutputParseError(
            f"Failed to parse reward.txt as float: {reward_content[:100]}"
        ) from e
    if not math.isfinite(value):
        raise VerifierOutputParseError(f"Non-finite reward in reward.txt: {value!r}")
    return value, None

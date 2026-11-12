"""Temporary unmodified grading comparison; remove after DeepSWE measurement."""

import shlex
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from inspect_ai.util import sandbox

from inspect_swallow._harbor.models import TaskConfig
from inspect_swallow._harbor.sandbox_utils import copy_directory_to_sandbox

_CACHE_SCRIPT = r"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

root = Path(sys.argv[2])
backup = Path(sys.argv[3])
excluded = {'.git', '.venv', 'node_modules', 'target'}
cache_names = {'__pycache__', '.pytest_cache'}

def caches():
    found = []
    for parent, dirs, _ in os.walk(root):
        for name in list(dirs):
            if name in excluded:
                dirs.remove(name)
            elif name in cache_names:
                found.append(Path(parent) / name)
                dirs.remove(name)
    return found

def remove(path):
    if path.is_symlink():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)

def digest(path):
    h = hashlib.sha256()
    for parent, dirs, files in os.walk(path):
        for name in sorted(dirs + files):
            child = Path(parent) / name
            h.update(str(child.relative_to(path)).encode())
            if child.is_symlink():
                h.update(os.readlink(child).encode())
            elif child.is_file():
                h.update(child.read_bytes())
    return h.hexdigest()

if sys.argv[1] == 'snapshot':
    remove(backup)
    backup.mkdir(parents=True)
    manifest = []
    for path in caches():
        relative = path.relative_to(root)
        destination = backup / 'files' / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(path, destination, symlinks=True, copy_function=shutil.copy2)
        manifest.append(str(relative))
    (backup / 'manifest.json').write_text(json.dumps(manifest))
elif sys.argv[1] == 'restore':
    manifest = json.loads((backup / 'manifest.json').read_text())
    for path in caches():
        remove(path)
    for relative in manifest:
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(backup / 'files' / relative, destination,
                        symlinks=True, copy_function=shutil.copy2)
        if digest(destination) != digest(backup / 'files' / relative):
            raise RuntimeError('cache restore did not match baseline: ' + relative)
else:
    raise ValueError('unknown cache operation')
"""


async def _cache_operation(operation: str) -> None:
    result = await sandbox().exec(
        [
            "python3", "-c", _CACHE_SCRIPT, operation,
            "/app", "/logs/deepswe-cache-baseline",
        ],
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Cache {operation} failed: {result.stderr}")


async def _temp_dir(name: str) -> str:
    template = f"/tmp/deepswe-verifier-{name}-XXXXXX"
    result = await sandbox().exec(
        [
            "sh", "-c",
            f"dir=$(mktemp -d {shlex.quote(template)}) && "
            'chmod 0777 "$dir" && printf %s "$dir"',
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Cannot prepare verifier temp directory: {result.stderr}")
    return result.stdout


async def prepare_comparison() -> str:
    """Save the initial cache state before the adjusted verifier runs."""
    await _cache_operation("snapshot")
    return await _temp_dir("adjusted-first")


async def _prepare_run(
    harbor_config: dict[str, Any], tests_dir: Path, patch: bytes, name: str
) -> str:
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
    await _cache_operation("restore")
    result = await sandbox().exec(
        [
            "sh",
            "-c",
            "rm -rf /logs/verifier /logs/artifacts /tests && "
            "mkdir -p /logs/verifier /logs/artifacts && chmod 0777 /logs/artifacts",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Cannot reset verifier files: {result.stderr}")
    await copy_directory_to_sandbox(tests_dir, "/tests")
    await sandbox().write_file("/logs/artifacts/model.patch", patch)
    return await _temp_dir(name)


async def compare_with_unmodified(
    *,
    raw_patch: bytes,
    adjusted_patch: bytes,
    adjusted_reward: float,
    harbor_config: dict[str, Any],
    tests_dir: Path,
    run_verifier: Callable[[dict[str, str]], Awaitable[tuple[Any, float, dict[str, Any] | None]]],
    original_env: dict[str, str],
    adjusted_env: dict[str, str],
    adjusted_verifier_script: tuple[str, bytes] | None = None,
) -> dict[str, Any]:
    """Run original grading and reverse-order diagnostic on differences."""

    async def grade(
        patch: bytes, env: dict[str, str], name: str, adjusted: bool = False
    ) -> dict[str, Any]:
        temp_dir = await _prepare_run(harbor_config, tests_dir, patch, name)
        if adjusted and adjusted_verifier_script is not None:
            path, script = adjusted_verifier_script
            await sandbox().write_file(path, script)
        result, reward, reward_dict = await run_verifier({**env, "TMPDIR": temp_dir})
        if reward < 0:
            raise RuntimeError(f"Verifier infrastructure failure ({reward})")
        return {
            "status": "scored",
            "reward": reward,
            "reward_dict": reward_dict,
            "exit_code": result.returncode,
        }

    original = await grade(raw_patch, original_env, "original-first-pair")
    metadata: dict[str, Any] = {"unmodified_grade": original}
    if original["reward"] != adjusted_reward:
        try:
            reverse_original = await grade(
                raw_patch, original_env, "original-reverse-pair"
            )
            reverse_adjusted = await grade(
                adjusted_patch, adjusted_env, "adjusted-reverse-pair", adjusted=True
            )
            metadata["reverse_order_check"] = {
                "status": (
                    "matched"
                    if reverse_original["reward"] == original["reward"]
                    and reverse_adjusted["reward"] == adjusted_reward
                    else "order_sensitive"
                ),
                "original_reward": reverse_original["reward"],
                "adjusted_reward": reverse_adjusted["reward"],
            }
        except Exception as exc:
            metadata["reverse_order_check"] = {
                "status": "error",
                "message": str(exc),
            }
    return metadata

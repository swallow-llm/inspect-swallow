"""Temporary comparison's cache restoration contract."""

import asyncio
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from inspect_swallow.deep_swe import comparison
from inspect_swallow.deep_swe.comparison import _CACHE_SCRIPT


def _cache_action(root: Path, backup: Path, action: str) -> None:
    subprocess.run(
        [sys.executable, "-c", _CACHE_SCRIPT, action, str(root), str(backup)],
        check=True,
        capture_output=True,
    )


def test_cache_snapshot_restores_preexisting_and_removes_new(tmp_path: Path) -> None:
    root = tmp_path / "app"
    backup = tmp_path / "backup"
    existing = root / "pkg" / "__pycache__"
    existing.mkdir(parents=True)
    (existing / "before.pyc").write_bytes(b"baseline")
    dependency = root / "node_modules" / "lib" / "__pycache__"
    dependency.mkdir(parents=True)
    (dependency / "keep.pyc").write_bytes(b"dependency")

    _cache_action(root, backup, "snapshot")
    (existing / "before.pyc").write_bytes(b"changed")
    (existing / "new.pyc").write_bytes(b"new")
    (root / ".pytest_cache").mkdir()
    (root / ".pytest_cache" / "lastfailed").write_text("failed")
    (dependency / "keep.pyc").write_bytes(b"changed dependency")

    _cache_action(root, backup, "restore")
    assert (existing / "before.pyc").read_bytes() == b"baseline"
    assert not (existing / "new.pyc").exists()
    assert not (root / ".pytest_cache").exists()
    assert (dependency / "keep.pyc").read_bytes() == b"changed dependency"


def test_comparison_reverses_order_when_rewards_differ(
    tmp_path: Path, monkeypatch
) -> None:
    prepared: list[tuple[bytes, str]] = []
    rewards = iter([0.0, 0.0, 1.0])
    scripts_seen: list[bytes] = []
    original_script = b'PYTEST_ADDOPTS="-q" bash /app/test.sh\n'
    adjusted_script = b'PYTEST_ADDOPTS="--continue-on-collection-errors -q" bash /app/test.sh\n'
    current_script = original_script

    async def prepare(config, tests_dir, patch, name):
        nonlocal current_script
        current_script = original_script
        prepared.append((patch, name))
        return f"/tmp/{name}"

    class FakeSandbox:
        async def write_file(self, path, content):
            nonlocal current_script
            assert path == "/tests/test.sh"
            current_script = content

    async def run(env):
        assert env["TMPDIR"].startswith("/tmp/")
        scripts_seen.append(current_script)
        reward = next(rewards)
        return SimpleNamespace(returncode=0), reward, {"reward": reward}

    monkeypatch.setattr(comparison, "_prepare_run", prepare)
    monkeypatch.setattr(comparison, "sandbox", lambda: FakeSandbox())
    metadata = asyncio.run(
        comparison.compare_with_unmodified(
            raw_patch=b"raw",
            adjusted_patch=b"adjusted",
            adjusted_reward=1.0,
            harbor_config={},
            tests_dir=tmp_path,
            run_verifier=run,
            original_env={},
            adjusted_env={"PYTEST_ADDOPTS": "--continue-on-collection-errors"},
            adjusted_verifier_script=("/tests/test.sh", adjusted_script),
        )
    )
    assert [patch for patch, _ in prepared] == [b"raw", b"raw", b"adjusted"]
    assert scripts_seen == [original_script, original_script, adjusted_script]
    assert metadata["unmodified_grade"]["reward"] == 0.0
    assert metadata["reverse_order_check"] == {
        "status": "matched",
        "original_reward": 0.0,
        "adjusted_reward": 1.0,
    }

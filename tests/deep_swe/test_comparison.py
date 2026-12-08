"""The temporary comparison restores the original verifier inputs once."""

import asyncio
import importlib
from pathlib import Path
from types import SimpleNamespace

scorer_module = importlib.import_module("inspect_swallow._harbor.scorer")


def test_unmodified_grade_uses_original_patch_script_and_env(
    tmp_path: Path, monkeypatch
) -> None:
    calls: list[tuple] = []

    class FakeSandbox:
        async def exec(self, command, **kwargs):
            calls.append(("exec", command, kwargs))
            return SimpleNamespace(returncode=0, stderr="")

        async def write_file(self, path, content):
            calls.append(("write", path, content))

    async def copy(tests_dir, destination):
        calls.append(("copy", tests_dir, destination))

    async def run(path, timeout, env, user, unset_env=()):
        calls.append(("run", path, timeout, env, user))
        return SimpleNamespace(returncode=0), 0.0, {"reward": 0.0}

    config = SimpleNamespace(
        metadata={"base_commit_hash": "base123"},
        environment=SimpleNamespace(workdir="/app"),
    )
    monkeypatch.setattr(scorer_module, "sandbox", lambda: FakeSandbox())
    monkeypatch.setattr(scorer_module.TaskConfig, "from_metadata", lambda _: config)
    monkeypatch.setattr(scorer_module, "copy_directory_to_sandbox", copy)
    monkeypatch.setattr(scorer_module, "_run_verifier", run)

    grade = asyncio.run(
        scorer_module._grade_unmodified(
            raw_patch=b"original",
            harbor_config={"task": "config"},
            tests_dir=tmp_path,
            container_test_path="/tests/test.sh",
            verifier_timeout_sec=1800,
            verifier_user=None,
            original_env={"TEST_DIR": "/tests"},
        )
    )

    assert grade == {
        "status": "scored",
        "reward": 0.0,
        "reward_dict": {"reward": 0.0},
        "exit_code": 0,
    }
    assert calls[0] == (
        "exec",
        ["bash", "-c", "git checkout -f base123 && git clean -fd"],
        {"cwd": "/app", "timeout": 60},
    )
    assert calls[1][1][0:2] == ["sh", "-c"]
    assert calls[2] == ("copy", tmp_path, "/tests")
    assert calls[3] == ("write", "/logs/artifacts/model.patch", b"original")
    assert calls[4] == ("run", "/tests/test.sh", 1800, {"TEST_DIR": "/tests"}, None)
    assert len(calls) == 5

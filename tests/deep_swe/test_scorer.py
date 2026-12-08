"""DeepSWE scoring opt-in and SWE-bench Pro default regression tests."""

import asyncio
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from inspect_swallow.deep_swe.patches import filter_model_patch
from inspect_swallow.deep_swe.pytest_options import (
    python_verifier_env,
    transform_python_test_script,
)

scorer_module = importlib.import_module("inspect_swallow._harbor.scorer")


class FakeSandbox:
    def __init__(self, patch: bytes = b"", reward: float = 1) -> None:
        self.patch = patch
        self.reward = reward
        self.verifier_envs: list[dict[str, str]] = []
        self.writes: list[tuple[str, bytes]] = []

    async def exec(self, command: list[str], **kwargs):
        if command[:3] == ["git", "apply", "--check"] and self.patch == b"garbage":
            return SimpleNamespace(returncode=1, stdout="", stderr="invalid patch")
        if command[:2] == ["sh", "-c"] and "/tests/test.sh" in command[-1]:
            self.verifier_envs.append(kwargs["env"])
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    async def read_file(self, path: str, text: bool = True):
        if path == "/logs/artifacts/model.patch":
            assert text is False
            return self.patch
        if path == "/logs/verifier/reward.json":
            return '{"reward": ' + str(self.reward) + '}'
        raise FileNotFoundError(path)

    async def write_file(self, path: str, content: bytes) -> None:
        self.writes.append((path, content))
        if path == "/logs/artifacts/model.patch":
            self.patch = content


def _state(tmp_path: Path, **metadata) -> SimpleNamespace:
    tests = tmp_path / "tests"
    tests.mkdir()
    test_script = tests / "test.sh"
    test_script.write_text("#!/bin/sh\n")
    return SimpleNamespace(
        metadata={"tests_dir": str(tests), "test_path": str(test_script), **metadata}
    )


def _mock_copy_and_cleanup(monkeypatch) -> None:
    async def noop(*args, **kwargs):
        return None

    monkeypatch.setattr(scorer_module, "copy_directory_to_sandbox", noop)
    monkeypatch.setattr(scorer_module, "cleanup_sandbox_directories", noop)
    monkeypatch.setattr(scorer_module, "cleanup_sandbox_env_vars", noop)


def test_default_scorer_does_not_filter_or_compare(tmp_path: Path, monkeypatch) -> None:
    fake = FakeSandbox()
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)

    score = asyncio.run(
        scorer_module.harbor_scorer()(
            _state(tmp_path, verifier_env={"CUSTOM": "value"}), None
        )
    )
    assert score.value == 1
    assert score.metadata == {"reward_dict": {"reward": 1}}
    assert fake.verifier_envs == [{"TEST_DIR": "/tests", "CUSTOM": "value"}]
    assert fake.writes == []


def test_negative_reward_switch_is_independent_of_patch_filter(
    tmp_path: Path, monkeypatch
) -> None:
    fake = FakeSandbox(reward=-1)
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)
    state = _state(tmp_path)

    assert asyncio.run(scorer_module.harbor_scorer()(state, None)).value == -1
    with pytest.raises(RuntimeError, match="Verifier infrastructure failure: -1"):
        asyncio.run(
            scorer_module.harbor_scorer(raise_on_negative_reward=True)(state, None)
        )


def test_deepswe_hooks_leave_non_python_verifier_unchanged(
    tmp_path: Path, monkeypatch
) -> None:
    fake = FakeSandbox()
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)
    state = _state(
        tmp_path,
        patch_filter_context={
            "runs_pytest": False,
            "test_patch_paths": [],
            "protected_paths": [],
        },
    )

    score = asyncio.run(
        scorer_module.harbor_scorer(
            patch_filter=filter_model_patch,
            verifier_script_transform=transform_python_test_script,
            verifier_env_transform=python_verifier_env,
            compare_unmodified=True,
        )(state, None)
    )

    assert fake.verifier_envs == [{"TEST_DIR": "/tests"}]
    assert "verifier_script_transform" not in score.metadata
    assert score.metadata["unmodified_grade"]["status"] == "skipped"


def test_python_verifier_rewrites_only_adjusted_script(
    tmp_path: Path, monkeypatch
) -> None:
    fake = FakeSandbox()
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)
    state = _state(
        tmp_path,
        patch_filter_context={
            "runs_pytest": True,
            "test_patch_paths": [],
            "protected_paths": [],
        },
    )
    original = b'PYTEST_ADDOPTS="-q" bash /app/test.sh\n'
    Path(state.metadata["test_path"]).write_bytes(original)

    async def compare(**kwargs):
        assert kwargs["original_env"].get("PYTEST_ADDOPTS") is None
        return {"status": "scored", "reward": 1}

    monkeypatch.setattr(scorer_module, "_grade_unmodified", compare)
    score = asyncio.run(
        scorer_module.harbor_scorer(
            patch_filter=filter_model_patch,
            verifier_script_transform=transform_python_test_script,
            verifier_env_transform=python_verifier_env,
            compare_unmodified=True,
        )(state, None)
    )
    assert score.metadata["verifier_script_transform"] == {"status": "rewritten"}
    assert fake.writes == [
        (
            "/tests/test.sh",
            b'PYTEST_ADDOPTS="--continue-on-collection-errors -q" '
            b"bash /app/test.sh\n",
        )
    ]


def test_deepswe_filters_patch_and_keeps_primary_score(
    tmp_path: Path, monkeypatch
) -> None:
    original_patch = (
        b"diff --git a/tests/test_hidden.py b/tests/test_hidden.py\n"
        b"new file mode 100644\n--- /dev/null\n+++ b/tests/test_hidden.py\n"
        b"@@ -0,0 +1 @@\n+def test_own(): pass\n"
    )
    fake = FakeSandbox(original_patch)
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)

    async def compare(**kwargs):
        assert kwargs["raw_patch"] == original_patch
        assert kwargs["original_env"]["PYTEST_ADDOPTS"] == "-q"
        return {"status": "scored", "reward": 0}

    monkeypatch.setattr(scorer_module, "_grade_unmodified", compare)
    score = asyncio.run(
        scorer_module.harbor_scorer(
            patch_filter=filter_model_patch,
            verifier_script_transform=transform_python_test_script,
            verifier_env_transform=python_verifier_env,
            compare_unmodified=True,
        )(
            _state(
                tmp_path,
                verifier_env={"PYTEST_ADDOPTS": "-q"},
                patch_filter_context={
                    "runs_pytest": True,
                    "test_patch_paths": ["tests/test_hidden.py"],
                    "protected_paths": [],
                },
            ),
            None,
        )
    )
    assert score.value == 1
    assert score.metadata["patch_filter"]["excluded_files"] == [
        {"path": "tests/test_hidden.py", "reason": "python_hidden_test_module"}
    ]
    assert score.metadata["unmodified_grade"]["reward"] == 0
    assert "TMPDIR" not in fake.verifier_envs[0]
    assert fake.verifier_envs[0]["PYTEST_ADDOPTS"] == (
        "-q --continue-on-collection-errors"
    )


def test_malformed_agent_patch_reaches_verifier_unchanged(
    tmp_path: Path, monkeypatch
) -> None:
    fake = FakeSandbox(b"garbage", reward=0)
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)
    score = asyncio.run(
        scorer_module.harbor_scorer(
            patch_filter=filter_model_patch
        )(
            _state(
                tmp_path,
                patch_filter_context={
                    "runs_pytest": False,
                    "test_patch_paths": [],
                    "protected_paths": [],
                },
            ),
            None,
        )
    )
    assert score.value == 0
    assert score.metadata["patch_filter"] == {
        "status": "invalid_original_patch",
        "excluded_files": [],
    }
    assert fake.patch == b"garbage"


def test_filter_cannot_turn_valid_patch_into_invalid_patch(
    tmp_path: Path, monkeypatch
) -> None:
    original_patch = (
        b"diff --git a/pkg/own_test.go b/pkg/own_test.go\n"
        b"new file mode 100644\n--- /dev/null\n+++ b/pkg/own_test.go\n"
        b"@@ -0,0 +1 @@\n+package pkg\n"
    )
    fake = FakeSandbox(original_patch)
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    _mock_copy_and_cleanup(monkeypatch)
    applies = iter([True, False])

    async def patch_applies(patch: bytes, workdir: str) -> bool:
        return next(applies)

    monkeypatch.setattr(scorer_module, "_patch_applies", patch_applies)
    with pytest.raises(RuntimeError, match="made a valid model.patch invalid"):
        asyncio.run(
            scorer_module.harbor_scorer(
                patch_filter=filter_model_patch
            )(
                _state(
                    tmp_path,
                    patch_filter_context={
                        "runs_pytest": False,
                        "test_patch_paths": ["pkg/hidden_test.go"],
                        "protected_paths": [],
                    },
                ),
                None,
            )
        )


class SubprocessSandbox:
    """Runs exec calls in a local shell so the verifier command is really executed."""

    def __init__(self, base_env: dict[str, str]) -> None:
        self.base_env = base_env
        self.max_output = 0

    async def exec(self, command: list[str], env=None, **kwargs):
        import subprocess

        proc = subprocess.run(
            command, env={**self.base_env, **(env or {})}, capture_output=True, text=True
        )
        self.max_output = max(self.max_output, len(proc.stdout), len(proc.stderr))
        return SimpleNamespace(
            returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr
        )


def test_verifier_output_goes_to_file_and_proxy_vars_are_unset(
    tmp_path: Path, monkeypatch
) -> None:
    output_file = tmp_path / "test-stdout.txt"
    script = tmp_path / "test.sh"
    # 3 MiB of output, then the proxy variables as the verifier sees them.
    script.write_text(
        "#!/bin/sh\n"
        "head -c 3145728 /dev/zero | tr '\\0' x\n"
        "echo\n"
        'echo "proxy=[${HTTP_PROXY:-}${https_proxy:-}${NO_PROXY:-}] keep=[$KEEP]"\n'
        "exit 3\n"
    )
    fake = SubprocessSandbox(
        {
            "PATH": "/usr/bin:/bin",
            "HTTP_PROXY": "http://172.20.0.1:18080",
            "https_proxy": "http://172.20.0.1:18080",
            "NO_PROXY": "localhost",
        }
    )
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    monkeypatch.setattr(scorer_module, "_VERIFIER_OUTPUT_PATH", str(output_file))
    monkeypatch.setattr(scorer_module, "_VERIFIER_OUTPUT_TAIL_BYTES", 1024)

    async def reward(exit_code: int):
        return 1.0, {"reward": 1, "exit_code": exit_code}

    monkeypatch.setattr(scorer_module, "_parse_reward_file", reward)

    result, value, reward_dict = asyncio.run(
        scorer_module._run_verifier(
            str(script),
            60,
            {"KEEP": "yes"},
            None,
            scorer_module.VerifierRunOptions(
                output_to_file=True, unset_env=scorer_module.PROXY_ENV_VARS
            ),
        )
    )

    assert value == 1.0
    assert reward_dict == {"reward": 1, "exit_code": 3}
    assert result.returncode == 3
    assert output_file.stat().st_size > 3 * 1024 * 1024
    assert fake.max_output < 2048
    assert result.stdout.startswith("[output truncated: showing last 1024 of ")
    assert result.stdout.rstrip().endswith("proxy=[] keep=[yes]")


def test_proxy_vars_are_kept_by_default(tmp_path: Path, monkeypatch) -> None:
    output_file = tmp_path / "test-stdout.txt"
    script = tmp_path / "test.sh"
    script.write_text('#!/bin/sh\necho "proxy=[$HTTP_PROXY]"\n')
    fake = SubprocessSandbox({"PATH": "/usr/bin:/bin", "HTTP_PROXY": "http://p:1"})
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    monkeypatch.setattr(scorer_module, "_VERIFIER_OUTPUT_PATH", str(output_file))

    async def reward(exit_code: int):
        return 0.0, None

    monkeypatch.setattr(scorer_module, "_parse_reward_file", reward)
    result, _, _ = asyncio.run(scorer_module._run_verifier(str(script), 60, {}, None))
    assert result.stdout == "proxy=[http://p:1]\n"


def _patch_local_verifier(monkeypatch, tmp_path: Path, base_env: dict[str, str]):
    fake = SubprocessSandbox({"PATH": "/usr/bin:/bin", **base_env})
    monkeypatch.setattr(scorer_module, "sandbox", lambda: fake)
    monkeypatch.setattr(
        scorer_module, "_VERIFIER_OUTPUT_PATH", str(tmp_path / "test-stdout.txt")
    )

    async def reward(exit_code: int):
        return float(exit_code), None

    monkeypatch.setattr(scorer_module, "_parse_reward_file", reward)
    return fake


def test_polling_verifier_returns_exit_code_and_output(
    tmp_path: Path, monkeypatch
) -> None:
    _patch_local_verifier(monkeypatch, tmp_path, {})
    script = tmp_path / "test.sh"
    # The daemon keeps running after the script exits, as mongod does.
    script.write_text("#!/bin/sh\nsleep 30 &\necho done\nexit 4\n")
    options = scorer_module.VerifierRunOptions(
        output_to_file=True, poll_interval_sec=0.05
    )

    started = __import__("time").monotonic()
    result, value, _ = asyncio.run(
        scorer_module._run_verifier(str(script), 60, {}, None, options)
    )

    assert __import__("time").monotonic() - started < 10
    assert (result.returncode, value, result.stdout) == (4, 4.0, "done\n")


def test_polling_verifier_times_out_and_stops_process(
    tmp_path: Path, monkeypatch
) -> None:
    _patch_local_verifier(monkeypatch, tmp_path, {})
    marker = tmp_path / "finished"
    script = tmp_path / "test.sh"
    script.write_text(f"#!/bin/sh\nsleep 3\ntouch {marker}\n")
    options = scorer_module.VerifierRunOptions(
        output_to_file=True, poll_interval_sec=0.05
    )

    with pytest.raises(TimeoutError):
        asyncio.run(scorer_module._run_verifier(str(script), 1, {}, None, options))
    __import__("time").sleep(3)
    assert not marker.exists()


def test_open_file_limit_is_raised_to_hard_limit(tmp_path: Path, monkeypatch) -> None:
    import resource

    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard == resource.RLIM_INFINITY or hard > 1_000_000:
        pytest.skip("hard limit too large to apply on this host")
    resource.setrlimit(resource.RLIMIT_NOFILE, (min(256, hard), hard))
    try:
        _patch_local_verifier(monkeypatch, tmp_path, {})
        script = tmp_path / "test.sh"
        script.write_text("#!/bin/sh\nulimit -Sn\n")
        for raise_limit, expected in ((False, str(min(256, hard))), (True, str(hard))):
            options = scorer_module.VerifierRunOptions(
                raise_open_file_limit=raise_limit
            )
            result, _, _ = asyncio.run(
                scorer_module._run_verifier(str(script), 60, {}, None, options)
            )
            assert result.stdout.strip() == expected
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def test_deepswe_scorer_run_options() -> None:
    import inspect as pyinspect

    from inspect_swallow.deep_swe import task as deepswe_task

    source = pyinspect.getsource(deepswe_task._deepswe_scorer)
    assert "output_to_file=True" in source
    assert "unset_env=PROXY_ENV_VARS" in source
    assert "raise_open_file_limit=True" in source
    assert "poll_interval_sec=" in source
    assert "gomaxprocs_from_cpus=True" in source
    assert {"HTTP_PROXY", "https_proxy", "NO_PROXY", "all_proxy"} <= set(
        scorer_module.PROXY_ENV_VARS
    )


def test_gomaxprocs_defaults_to_task_cpus(tmp_path: Path, monkeypatch) -> None:
    _patch_local_verifier(monkeypatch, tmp_path, {})
    script = tmp_path / "test.sh"
    script.write_text('#!/bin/sh\necho "gomaxprocs=[${GOMAXPROCS:-}]"\n')
    base = scorer_module.VerifierRunOptions(gomaxprocs_from_cpus=True)
    config = {"harbor_config": {"environment": {"cpus": 2}}}

    def run(options, env):
        result, _, _ = asyncio.run(
            scorer_module._run_verifier(str(script), 60, env, None, options)
        )
        return result.stdout.strip()

    resolved = scorer_module._resolve_run_options(base, config)
    assert resolved.gomaxprocs == 2
    assert run(resolved, {}) == "gomaxprocs=[2]"
    # A value the task already sets is kept.
    assert run(resolved, {"GOMAXPROCS": "7"}) == "gomaxprocs=[7]"
    # An explicit CPU override wins over the task's CPUs.
    assert (
        scorer_module._resolve_run_options(base, {**config, "sandbox_cpus": 4}).gomaxprocs
        == 4
    )
    # Off by default, and without a CPU count nothing is set.
    assert scorer_module._resolve_run_options(
        scorer_module.VerifierRunOptions(), config
    ).gomaxprocs is None
    assert scorer_module._resolve_run_options(base, {}).gomaxprocs is None
    assert run(scorer_module.VerifierRunOptions(), {}) == "gomaxprocs=[]"


def test_default_options_keep_exec_output_unchanged(
    tmp_path: Path, monkeypatch
) -> None:
    """SWE-bench Pro uses the defaults: output stays in the exec result."""
    _patch_local_verifier(monkeypatch, tmp_path, {})
    script = tmp_path / "test.sh"
    script.write_text("#!/bin/sh\necho out\necho err >&2\nexit 2\n")

    result, value, _ = asyncio.run(scorer_module._run_verifier(str(script), 60, {}, None))

    assert (result.returncode, value) == (2, 2.0)
    assert (result.stdout, result.stderr) == ("out\n", "err\n")
    assert not (tmp_path / "test-stdout.txt").exists()
    with pytest.raises(ValueError, match="requires output_to_file"):
        scorer_module.VerifierRunOptions(poll_interval_sec=10)


def test_patch_applies_check_runs_in_task_workdir(monkeypatch) -> None:
    calls: list[dict] = []

    class Recorder(FakeSandbox):
        async def exec(self, command, **kwargs):
            calls.append(kwargs)
            return await super().exec(command, **kwargs)

    monkeypatch.setattr(scorer_module, "sandbox", lambda: Recorder())
    assert asyncio.run(scorer_module._patch_applies(b"diff --git a/x b/x\n", "/work"))
    assert calls[0]["cwd"] == "/work"

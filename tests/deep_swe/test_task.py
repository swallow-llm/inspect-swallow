"""DeepSWE task wiring and commit setup tests."""

import asyncio
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from inspect_ai.tool import update_plan

from inspect_swallow._harbor.task_dir import HarborTask
from inspect_swallow.deep_swe import solvers
from inspect_swallow.swebench_pro import solvers as shared_solvers

task_module = importlib.import_module("inspect_swallow.deep_swe.task")


def _harbor_task(root: Path, test_script: str = "#!/bin/sh\nexit 0\n") -> HarborTask:
    root.mkdir()
    (root / "instruction.md").write_text("Implement and commit the change.\n")
    (root / "environment").mkdir()
    (root / "tests").mkdir()
    (root / "tests" / "test.sh").write_text(test_script)
    (root / "tests" / "test.patch").write_text("")
    (root / "solution").mkdir()
    (root / "solution" / "solution.patch").write_text("")
    (root / "task.toml").write_text(
        "[environment]\n"
        'docker_image = "example.invalid/deepswe:test"\n'
        "cpus = 2\n"
        "memory_mb = 8192\n"
        "storage_mb = 20480\n"
        "[agent]\n"
        'network_mode = "no-network"\n'
        "[verifier]\n"
        'network_mode = "no-network"\n'
    )
    return HarborTask(root)


def test_task_defaults_and_compose_override(tmp_path: Path, monkeypatch) -> None:
    harbor_task = _harbor_task(tmp_path / "task")
    monkeypatch.setattr(task_module, "load_hub_tasks", lambda **kwargs: [harbor_task])

    evaluation = task_module.deepswe_v1_1()
    sample = evaluation.dataset[0]
    daytona = sample.sandbox.config.extensions["x-daytona"]
    assert evaluation.working_limit == 5400
    assert evaluation.message_limit is None
    assert evaluation.setup is not None
    assert sample.sandbox.config.services["default"].network_mode == "none"
    assert daytona["resources"] == {"cpu": 2, "memory": 8, "disk": 20}
    assert daytona["ephemeral"] is True
    assert daytona["auto_stop_interval"] == 120

    overridden = task_module.deepswe_v1_1(
        compose_extensions={
            "x-daytona": {"auto_stop_interval": 180, "resources": {"disk": 30}},
            "x-custom": {"enabled": True},
        }
    )
    overridden_extensions = overridden.dataset[0].sandbox.config.extensions
    assert overridden_extensions["x-daytona"]["resources"] == {
        "cpu": 2,
        "memory": 8,
        "disk": 30,
    }
    assert overridden_extensions["x-daytona"]["ephemeral"] is True
    assert overridden_extensions["x-daytona"]["auto_stop_interval"] == 180
    assert overridden_extensions["x-custom"] == {"enabled": True}


def test_python_task_adds_verifier_setting_only_for_deepswe(
    tmp_path: Path, monkeypatch
) -> None:
    harbor_task = _harbor_task(
        tmp_path / "task",
        "#!/bin/sh\n# pytest is mentioned only in a comment\nnpx vitest run\n",
    )
    pytest_task = _harbor_task(
        tmp_path / "pytest_task", "#!/bin/sh\npython3 -m pytest tests\n"
    )
    monkeypatch.setattr(
        task_module, "load_hub_tasks", lambda **kwargs: [harbor_task, pytest_task]
    )
    samples = task_module.deepswe_v1_1().dataset
    assert samples[0].metadata["patch_filter_context"]["runs_pytest"] is False
    sample = samples[1]
    assert sample.metadata["patch_filter_context"]["runs_pytest"] is True
    assert "verifier_env_transform" not in sample.metadata
    assert "verifier_script_transform" not in sample.metadata


def test_git_identity_setup_runs_before_agent(monkeypatch) -> None:
    calls: list[list[str]] = []

    class FakeSandbox:
        async def exec(self, command: list[str]):
            calls.append(command)
            return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(solvers, "sandbox", lambda: FakeSandbox())
    state = object()
    assert asyncio.run(solvers.configure_git_identity()(state, None)) is state
    assert calls == [
        ["git", "config", "--global", "user.name", "DeepSWE Agent"],
        ["git", "config", "--global", "user.email", "deepswe-agent@example.invalid"],
    ]


def test_git_identity_setup_fails_if_configuration_fails(monkeypatch) -> None:
    class FakeSandbox:
        async def exec(self, command: list[str]):
            return SimpleNamespace(returncode=1, stderr="cannot write config")

    monkeypatch.setattr(solvers, "sandbox", lambda: FakeSandbox())
    with pytest.raises(RuntimeError, match="cannot write config"):
        asyncio.run(solvers.configure_git_identity()(object(), None))


def test_shared_agent_keeps_swebench_pro_defaults(monkeypatch) -> None:
    captured: list[dict] = []

    def fake_react(**kwargs):
        captured.append(kwargs)

        async def fake_agent(state):
            return state

        return fake_agent

    monkeypatch.setattr(shared_solvers, "react", fake_react)
    shared_solvers.swe_bench_agent_with_inspect_tool_support()
    shared_solvers.swe_bench_agent_with_inspect_tool_support(
        prompt=solvers.DEEPSWE_PROMPT,
        extra_tools=[update_plan()],
    )
    standard, deep_swe = captured
    assert len(standard["tools"]) == 3
    assert "You do NOT need to change branches or commit the fix" in standard["prompt"]
    assert len(deep_swe["tools"]) == 4
    assert "Commit all final changes" in deep_swe["prompt"]

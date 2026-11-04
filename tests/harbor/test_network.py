"""Network policy regression tests for Harbor task conversion."""

from pathlib import Path

import pytest

from inspect_swallow._harbor.converters import harbor_to_compose_config
from inspect_swallow._harbor.loader import _build_harbor_tasks
from inspect_swallow._harbor.task_dir import HarborTask


def _task_dir(
    root: Path,
    *,
    environment_mode: str | None = None,
    agent_mode: str | None = None,
    verifier_mode: str | None = None,
    compose: bool = False,
    legacy_allow_internet: bool | None = None,
) -> Path:
    root.mkdir()
    (root / "instruction.md").write_text("Fix the issue.\n")
    (root / "tests").mkdir()
    (root / "tests" / "test.sh").write_text("#!/bin/sh\nexit 0\n")
    environment_dir = root / "environment"
    environment_dir.mkdir()

    lines = ["[environment]", 'docker_image = "example.invalid/task:latest"']
    if environment_mode is not None:
        lines.append(f'network_mode = "{environment_mode}"')
    if legacy_allow_internet is not None:
        lines.append(f"allow_internet = {str(legacy_allow_internet).lower()}")
    if agent_mode is not None:
        lines.extend(["[agent]", f'network_mode = "{agent_mode}"'])
    if verifier_mode is not None:
        lines.extend(["[verifier]", f'network_mode = "{verifier_mode}"'])
    (root / "task.toml").write_text("\n".join(lines) + "\n")

    if compose:
        (environment_dir / "docker-compose.yaml").write_text(
            "services:\n"
            "  main:\n"
            "    image: example.invalid/task:latest\n"
            "    networks: [internal]\n"
            "  helper:\n"
            "    image: example.invalid/helper:latest\n"
            "    networks: [internal]\n"
            "networks:\n"
            "  internal: {}\n"
        )
    return root


@pytest.mark.parametrize(
    ("environment_mode", "agent_mode", "verifier_mode", "expected"),
    [
        (None, None, None, "bridge"),
        ("no-network", None, None, "none"),
        ("no-network", "no-network", None, "none"),
        (None, "no-network", "no-network", "none"),
        ("no-network", "public", "public", "bridge"),
    ],
)
def test_network_precedence(
    tmp_path: Path,
    environment_mode: str | None,
    agent_mode: str | None,
    verifier_mode: str | None,
    expected: str,
) -> None:
    task_dir = _task_dir(
        tmp_path / "task",
        environment_mode=environment_mode,
        agent_mode=agent_mode,
        verifier_mode=verifier_mode,
    )
    task = _build_harbor_tasks([task_dir])[0]
    config = harbor_to_compose_config(task)
    assert config.services["default"].network_mode == expected


@pytest.mark.parametrize(
    ("agent_mode", "verifier_mode"),
    [
        ("no-network", "public"),
        ("public", "no-network"),
        ("no-network", None),
        ("allowlist", "no-network"),
    ],
)
def test_network_transition_is_rejected(
    tmp_path: Path, agent_mode: str, verifier_mode: str | None
) -> None:
    task_dir = _task_dir(
        tmp_path / "task", agent_mode=agent_mode, verifier_mode=verifier_mode
    )
    with pytest.raises(NotImplementedError, match="network policy change.*task"):
        _build_harbor_tasks([task_dir])
    with pytest.raises(NotImplementedError, match="Network policy changes"):
        harbor_to_compose_config(HarborTask(task_dir))


def test_no_network_applies_to_all_compose_services(tmp_path: Path) -> None:
    task_dir = _task_dir(
        tmp_path / "task",
        agent_mode="no-network",
        verifier_mode="no-network",
        compose=True,
    )
    task = _build_harbor_tasks([task_dir])[0]
    config = harbor_to_compose_config(task)
    assert {name: service.network_mode for name, service in config.services.items()} == {
        "main": "none",
        "helper": "none",
    }
    assert all(service.networks is None for service in config.services.values())


def test_legacy_allow_internet_false_still_blocks_network(tmp_path: Path) -> None:
    task_dir = _task_dir(tmp_path / "task", legacy_allow_internet=False)
    task = _build_harbor_tasks([task_dir])[0]
    assert harbor_to_compose_config(task).services["default"].network_mode == "none"

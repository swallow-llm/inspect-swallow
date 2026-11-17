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
            "language": "go",
            "test_patch_paths": [],
            "protected_paths": [],
        },
    )

    score = asyncio.run(
        scorer_module.harbor_scorer(
            patch_filter=filter_model_patch,
            verifier_script_transform=transform_python_test_script,
            verifier_extra_env=python_verifier_env,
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
            "language": "python",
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
            verifier_extra_env=python_verifier_env,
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
            verifier_extra_env=python_verifier_env,
            compare_unmodified=True,
        )(
            _state(
                tmp_path,
                verifier_env={"PYTEST_ADDOPTS": "-q"},
                patch_filter_context={
                    "language": "python",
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
                    "language": "go",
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

    async def patch_applies(patch: bytes) -> bool:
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
                        "language": "go",
                        "test_patch_paths": ["pkg/hidden_test.go"],
                        "protected_paths": [],
                    },
                ),
                None,
            )
        )

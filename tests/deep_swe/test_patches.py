"""DeepSWE patch filtering against actual Git-generated diffs."""

import subprocess
from pathlib import Path

from inspect_swallow.deep_swe.patches import filter_model_patch, patch_paths


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    )


def _patch(root: Path, files: dict[str, str | bytes]) -> bytes:
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "user.email", "test@example.invalid")
    (root / "README.md").write_text("base\n")
    _git(root, "add", ".")
    _git(root, "commit", "-qm", "base")
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content)
    _git(root, "add", ".")
    return subprocess.run(
        ["git", "diff", "--binary", "--cached"],
        cwd=root,
        capture_output=True,
        check=True,
    ).stdout


def _applies(root: Path, patch: bytes) -> bool:
    _git(root, "reset", "-q")
    _git(root, "clean", "-fd")
    if not patch.strip():
        return True
    result = subprocess.run(
        ["git", "apply", "--check", "-"],
        cwd=root,
        input=patch,
        capture_output=True,
    )
    return result.returncode == 0


def test_go_filters_test_patch_directories_and_protects_solution(tmp_path: Path) -> None:
    root = tmp_path / "go"
    original = _patch(
        root,
        {
            "pkg/impl.go": "package pkg\n",
            "pkg/extra_test.go": "package pkg\n",
            "pkg/protected_test.go": "package pkg\n",
            "other/extra_test.go": "package other\n",
            "root_test.go": "package main\n",
        },
    )
    processed, excluded = filter_model_patch(
        original,
        {"patch_filter_context": {
            "runs_pytest": False,
            "test_patch_paths": ["pkg/hidden_test.go", "go.mod"],
            "protected_paths": ["pkg/protected_test.go"],
        }},
    )
    assert excluded == [
        {"path": "pkg/extra_test.go", "reason": "go_test_patch_directory"},
        {"path": "root_test.go", "reason": "go_test_patch_directory"},
    ]
    assert set(patch_paths(processed)) == {
        "pkg/impl.go", "pkg/protected_test.go", "other/extra_test.go"
    }
    assert _applies(root, processed)


def test_python_filters_file_and_package_name_collisions(tmp_path: Path) -> None:
    root = tmp_path / "python"
    original = _patch(
        root,
        {
            "src/implementation.py": "VALUE = 1\n",
            "tests/test_hidden.py": "def test_own(): pass\n",
            "tests/test_validated.py": "def test_own(): pass\n",
            "tests/test_other.py": "def test_own(): pass\n",
            "src/__init__.py": "from .implementation import VALUE\n",
        },
    )
    processed, excluded = filter_model_patch(
        original,
        {"patch_filter_context": {
            "runs_pytest": True,
            "test_patch_paths": [
                "hidden/test_hidden.py", "tests/test_validated/__init__.py",
                "tests/conftest.py",
            ],
            "protected_paths": ["src/__init__.py"],
        }},
    )
    assert {entry["path"] for entry in excluded} == {
        "tests/test_hidden.py", "tests/test_validated.py"
    }
    assert set(patch_paths(processed)) == {
        "src/implementation.py", "tests/test_other.py", "src/__init__.py"
    }
    assert _applies(root, processed)


def test_git_quoted_paths_and_binary_blocks_are_preserved(tmp_path: Path) -> None:
    root = tmp_path / "quoted"
    original = _patch(
        root,
        {
            "pkg/space name_test.go": "package pkg\n",
            "pkg/café.go": "package pkg\n",
            "pkg/data.bin": b"\x00\x01\xff",
        },
    )
    processed, excluded = filter_model_patch(
        original,
        {"patch_filter_context": {
            "runs_pytest": False,
            "test_patch_paths": ["pkg/hidden_test.go"],
            "protected_paths": [],
        }},
    )
    assert [entry["path"] for entry in excluded] == ["pkg/space name_test.go"]
    assert set(patch_paths(processed)) == {"pkg/café.go", "pkg/data.bin"}
    assert b"GIT binary patch" in processed
    assert _applies(root, processed)

"""File-level patch filtering for DeepSWE's agent-authored tests."""

import os
import posixpath
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any


@dataclass(frozen=True)
class FileDiff:
    old_path: str
    new_path: str
    content: bytes


def _git_token(header: bytes, start: int) -> tuple[bytes, int]:
    """Read one Git path token, including Git's quoted C-style escapes."""
    while start < len(header) and header[start] == 32:
        start += 1
    if start >= len(header):
        raise ValueError("Missing path in Git diff header")
    if header[start] != 34:
        end = header.find(b" ", start)
        if end < 0:
            end = len(header)
        return header[start:end], end

    result = bytearray()
    index = start + 1
    escapes = {97: 7, 98: 8, 102: 12, 110: 10, 114: 13, 116: 9, 118: 11}
    while index < len(header):
        char = header[index]
        if char == 34:
            return bytes(result), index + 1
        if char != 92:
            result.append(char)
            index += 1
            continue
        index += 1
        if index >= len(header):
            break
        escaped = header[index]
        if 48 <= escaped <= 55:
            digits = header[index : index + 3]
            digits = digits[: next((i for i, c in enumerate(digits) if c < 48 or c > 55), len(digits))]
            result.append(int(digits, 8))
            index += len(digits)
        else:
            result.append(escapes.get(escaped, escaped))
            index += 1
    raise ValueError("Unterminated quoted path in Git diff header")


def _header_paths(header: bytes) -> tuple[str, str]:
    line = header.removesuffix(b"\n").removesuffix(b"\r")
    if not line.startswith(b"diff --git "):
        raise ValueError("Not a Git file diff header")
    remainder = line[len(b"diff --git ") :]
    if remainder.startswith(b'"'):
        old, end = _git_token(remainder, 0)
        new, end = _git_token(remainder, end)
        if remainder[end:].strip():
            raise ValueError(f"Invalid Git file diff header: {line!r}")
    else:
        # Git does not necessarily quote paths containing spaces in this
        # header, even though it quotes non-ASCII paths.
        boundary = remainder.find(b" b/")
        if boundary < 0:
            raise ValueError(f"Invalid Git file diff header: {line!r}")
        old, new = remainder[:boundary], remainder[boundary + 1 :]
    if not old.startswith(b"a/") or not new.startswith(b"b/"):
        raise ValueError(f"Invalid Git file diff header: {line!r}")
    return os.fsdecode(old[2:]), os.fsdecode(new[2:])


def file_diffs(patch: bytes) -> list[FileDiff]:
    """Split a Git patch into complete per-file blocks without editing hunks."""
    if not patch.strip():
        return []
    lines = patch.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.startswith(b"diff --git ")]
    if not starts or b"".join(lines[: starts[0]]).strip():
        raise ValueError("Patch does not start with a Git file diff")
    starts.append(len(lines))
    return [
        FileDiff(*_header_paths(lines[start]), b"".join(lines[start:end]))
        for start, end in zip(starts, starts[1:])
    ]


def patch_paths(patch: bytes) -> list[str]:
    """All old and new paths changed by a Git patch."""
    return list(
        dict.fromkeys(
            path
            for diff in file_diffs(patch)
            for path in (diff.old_path, diff.new_path)
        )
    )


def filter_model_patch(
    patch: bytes, context: dict[str, Any]
) -> tuple[bytes, list[dict[str, str]]]:
    """Drop only matching Go/Python test file blocks from ``model.patch``."""
    language = context["language"].lower()
    test_paths = set(context["test_patch_paths"])
    protected = set(context["protected_paths"])
    go_dirs = {posixpath.dirname(path) for path in test_paths}
    python_modules = {
        PurePosixPath(path).stem
        for path in test_paths
        if path.endswith(".py")
        and (PurePosixPath(path).name.startswith("test_") or path.endswith("_test.py"))
    }
    python_modules.update(
        PurePosixPath(path).parent.name
        for path in test_paths
        if PurePosixPath(path).name == "__init__.py"
    )

    kept: list[bytes] = []
    excluded: list[dict[str, str]] = []
    for diff in file_diffs(patch):
        paths = {diff.old_path, diff.new_path}
        path = diff.new_path
        reason: str | None = None
        if not paths & protected:
            if language == "go" and path.endswith("_test.go"):
                if posixpath.dirname(path) in go_dirs:
                    reason = "go_test_patch_directory"
            elif language == "python" and (
                path.endswith("_test.py")
                or (
                    PurePosixPath(path).name.startswith("test_")
                    and path.endswith(".py")
                )
            ):
                if PurePosixPath(path).stem in python_modules:
                    reason = "python_hidden_test_module"
        if reason:
            excluded.append({"path": path, "reason": reason})
        else:
            kept.append(diff.content)
    return b"".join(kept), excluded

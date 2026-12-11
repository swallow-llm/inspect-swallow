"""File-level patch filtering for DeepSWE's agent-authored tests."""

import os
import posixpath
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any


@dataclass(frozen=True)
class FileDiff:
    old_path: str
    new_path: str
    content: bytes


_QUOTED = re.compile(rb'"((?:[^"\\]|\\.)*)"', re.DOTALL)
_ESCAPE = re.compile(rb"\\([0-7]{1,3}|.)", re.DOTALL)
_SIMPLE_ESCAPES = {
    b"a": b"\a", b"b": b"\b", b"f": b"\f", b"n": b"\n",
    b"r": b"\r", b"t": b"\t", b"v": b"\v",
}


def _unquote(body: bytes) -> bytes:
    """Decode Git's C-style quoted path (octal and simple escapes)."""

    def decode(match: re.Match[bytes]) -> bytes:
        code = match[1]
        if code[:1].isdigit():
            return bytes([int(code, 8) & 0xFF])
        return _SIMPLE_ESCAPES.get(code, code)

    return _ESCAPE.sub(decode, body)


def _take_path(rest: bytes) -> tuple[bytes, bytes]:
    """Split one (possibly quoted) path token off the front of ``rest``."""
    rest = rest.lstrip(b" ")
    quoted = _QUOTED.match(rest)
    if quoted:
        return _unquote(quoted[1]), rest[quoted.end() :]
    token, _, tail = rest.partition(b" ")
    return token, tail


def _header_paths(header: bytes) -> tuple[str, str]:
    line = header.removesuffix(b"\n").removesuffix(b"\r")
    if not line.startswith(b"diff --git "):
        raise ValueError("Not a Git file diff header")
    remainder = line[len(b"diff --git ") :]
    if remainder.startswith(b'"'):
        old, rest = _take_path(remainder)
    else:
        boundary = remainder.find(b' "b/')
        if boundary < 0:
            boundary = remainder.find(b" b/")
        if boundary < 0:
            raise ValueError(f"Invalid Git file diff header: {line!r}")
        old, rest = remainder[:boundary], remainder[boundary + 1 :]
    rest = rest.lstrip(b" ")
    if rest.startswith(b'"'):
        new, tail = _take_path(rest)
        if tail.strip():
            raise ValueError(f"Invalid Git file diff header: {line!r}")
    else:
        new = rest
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
    patch: bytes, metadata: dict[str, Any]
) -> tuple[bytes, list[dict[str, str]]]:
    """Drop only matching Go/Python test file blocks from ``model.patch``.

    Reads the sample's ``patch_filter_context`` (see ``task.py``).
    """
    context = metadata["patch_filter_context"]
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
            if path.endswith("_test.go"):
                if posixpath.dirname(path) in go_dirs:
                    reason = "go_test_patch_directory"
            elif (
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

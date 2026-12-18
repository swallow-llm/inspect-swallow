"""Keep DeepSWE's pytest collection option through verifier-local overrides."""

from typing import Any

COLLECTION_OPTION = b"--continue-on-collection-errors"
_ASSIGNMENT = b'PYTEST_ADDOPTS="'


def add_collection_option_to_test_script(script: bytes) -> bytes:
    """Add the option to the verifier's inline PYTEST_ADDOPTS assignments."""
    lines: list[bytes] = []
    for line in script.splitlines(keepends=True):
        stripped = line.lstrip(b" \t")
        if stripped.startswith(_ASSIGNMENT):
            prefix_length = len(line) - len(stripped) + len(_ASSIGNMENT)
            closing_quote = line.find(b'"', prefix_length)
            if closing_quote < 0:
                raise ValueError("Unterminated PYTEST_ADDOPTS assignment in test.sh")
            options = line[prefix_length:closing_quote].split()
            if COLLECTION_OPTION not in options:
                line = (
                    line[:prefix_length]
                    + COLLECTION_OPTION
                    + b" "
                    + line[prefix_length:]
                )
        lines.append(line)
    return b"".join(lines)


def transform_python_test_script(
    script: bytes, metadata: dict[str, Any]
) -> bytes | None:
    """Rewrite only verifier scripts that run pytest."""
    if not metadata.get("patch_filter_context", {}).get("runs_pytest"):
        return None
    return add_collection_option_to_test_script(script)


def python_verifier_env(
    metadata: dict[str, Any], env: dict[str, str]
) -> dict[str, str]:
    """Add pytest's collection option to the verifier env, pytest verifiers only."""
    if not metadata.get("patch_filter_context", {}).get("runs_pytest"):
        return env
    existing = env.get("PYTEST_ADDOPTS", "")
    return {
        **env,
        "PYTEST_ADDOPTS": f"{existing} {COLLECTION_OPTION.decode()}".strip(),
    }

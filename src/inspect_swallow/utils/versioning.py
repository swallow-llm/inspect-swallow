"""Task version handling.

Treats each task's `eval.yaml` as the single source of truth for its
version, so the version used at runtime (`Task.version`/`Task.metadata`) can never drift from what's declared in `eval.yaml`.

`TaskVersion` is adapted from inspect_evals' `inspect_evals.metadata`
(https://github.com/UKGovernmentBEIS/inspect_evals). See inspect_evals's TASK_VERSIONING.md for the `N-X` versioning scheme.
"""

import re
from pathlib import Path
from typing import Any

import yaml


class TaskVersion:
    """Examples: 1-A, 2-A, 1-B, 2-B"""

    pattern = re.compile(r"^\d+-[A-Z]$")

    def __init__(self, value: str):
        if not isinstance(value, str):
            raise TypeError("TaskVersion must be a string")
        if not self.pattern.fullmatch(value):
            raise ValueError(
                f"version must be like '1-A', '2-B', got '{value}'. "
                "See: https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/TASK_VERSIONING.md"
            )

        comparability_version, interface_version = value.split("-")

        self.full_version = value
        self.comparability_version = int(comparability_version)
        self.interface_version = interface_version

    def __str__(self) -> str:
        return self.full_version

    def to_metadata(self) -> dict[str, Any]:
        return {
            "full_task_version": self.full_version,
            "task_interface_version": self.interface_version,
            "task_comparability_version": self.comparability_version,
        }


def load_eval_version(eval_dir: Path) -> TaskVersion:
    """Read the `version` field from `eval_dir/eval.yaml`."""
    yaml_path = eval_dir / "eval.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or "version" not in data:
        raise ValueError(f"'{yaml_path}' is missing a top-level 'version' field")
    return TaskVersion(data["version"])

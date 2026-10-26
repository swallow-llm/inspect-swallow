"""Location of the local task cache."""

import os
from pathlib import Path

CACHE_DIR_ENV = "INSPECT_HARBOR_CACHE_DIR"
_DEFAULT_CACHE_DIR = Path("~/.cache/inspect_harbor/tasks")


def cache_root() -> Path:
    """Root directory for downloaded tasks.

    Defaults to ``~/.cache/inspect_harbor/tasks``; override with the
    ``INSPECT_HARBOR_CACHE_DIR`` environment variable. Callers create
    subdirectories as needed.
    """
    override = os.environ.get(CACHE_DIR_ENV)
    return Path(override if override else _DEFAULT_CACHE_DIR).expanduser()


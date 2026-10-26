"""Task filtering."""

from collections.abc import Callable
from fnmatch import fnmatch
from typing import TypeVar

T = TypeVar("T")


def filter_entries(
    entries: list[T],
    name: Callable[[T], str],
    include: list[str] | None,
    exclude: list[str] | None,
    n_tasks: int | None,
) -> list[T]:
    """Apply Harbor's dataset filters to task entries, preserving order.

    ``include`` and ``exclude`` are glob patterns matched with ``fnmatch``
    against ``name(entry)``; ``n_tasks`` truncates the result after
    filtering. Entries are filtered individually, so duplicate names are
    kept or dropped one by one exactly as Harbor does.

    Raises:
        ValueError: When ``include`` is given and matches no task.
    """
    filtered = entries
    if include:
        filtered = [e for e in filtered if any(fnmatch(name(e), p) for p in include)]
        if not filtered:
            available = sorted(name(e) for e in entries)
            raise ValueError(
                f"No tasks matched the filter(s) {include}. There are "
                f"{len(available)} tasks available in this dataset. "
                f"Example task names: {available[:5]}"
            )
    if exclude:
        filtered = [
            e for e in filtered if not any(fnmatch(name(e), p) for p in exclude)
        ]
    if n_tasks is not None:
        filtered = filtered[:n_tasks]
    return filtered


from typing import Any

from typing_extensions import TypedDict


class BrowsingProviders(TypedDict, total=False):
    tavily: dict[str, Any] | bool
    """Tavily Extract provider. True or dict to enable (with options), False to disable."""

    web_browser: bool
    """No longer supported: must be False or omitted. Inspect AI removed its web_browser tool
    (inspect_ai 0.3.288, UKGovernmentBEIS/inspect_ai#5497), so tasks reject True."""

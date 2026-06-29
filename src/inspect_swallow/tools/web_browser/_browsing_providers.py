from typing import Any

from typing_extensions import TypedDict


class BrowsingProviders(TypedDict, total=False):
    tavily: dict[str, Any] | bool
    """Tavily Extract provider. True or dict to enable (with options), False to disable."""

    web_browser: bool
    """Enable headless Chromium web_browser tools. Requires a Docker sandbox."""

import os
from typing import Literal
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel
from tenacity import (
    RetryError,
    retry,
    retry_if_exception,
    stop_after_attempt,
    stop_after_delay,
    wait_exponential_jitter,
)

from inspect_ai._util.error import PrerequisiteError
from inspect_ai._util.httpx import httpx_should_retry, log_httpx_retry_attempt
from inspect_ai.tool._tool import Tool, ToolError, ToolResult, tool


class TavilyExtractOptions(BaseModel):
    extract_depth: Literal["basic", "advanced"] | None = None
    format: Literal["markdown", "text"] | None = None
    query: str | None = None
    chunks_per_source: int | None = None  # 1-5, requires query
    include_images: bool | None = None
    include_favicon: bool | None = None
    timeout: float | None = None  # 1.0-60.0
    include_usage: bool | None = None
    # not a Tavily API option: URLs on these domains or their subdomains are rejected client-side
    blocked_domains: list[str] | None = None


def _is_blocked(url: str, blocked_domains: list[str]) -> bool:
    host = (urlparse(url if "://" in url else f"https://{url}").hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith(f".{d}") for d in blocked_domains)


@tool(parallel=True)
def tavily_extract(options: TavilyExtractOptions | dict | None = None) -> Tool:
    """Tavily Extract tool for fetching web page content.

    Uses the Tavily Extract API to retrieve the full content of a URL.
    Requires TAVILY_API_KEY environment variable.
    Does not require a sandbox.
    """
    if isinstance(options, dict):
        options = TavilyExtractOptions.model_validate(options)
    api_options = (options or TavilyExtractOptions()).model_dump(exclude_none=True)
    blocked_domains = [d.lower().rstrip(".") for d in api_options.pop("blocked_domains", [])]

    async def execute(url: str) -> ToolResult:
        """Fetch and extract the full content of a web page.

        Use this tool to read the content of a specific URL returned by web_search
        or otherwise known. Returns the page in specified format.

        Args:
            url (str): URL of the web page to extract content from.

        Returns:
            Target URL and extracted page content in markdown (or plain text) format.
        """
        if blocked_domains:
            try:
                blocked = _is_blocked(url, blocked_domains)
            except ValueError as ex:
                raise ToolError(f"Invalid URL: {url}") from ex
            if blocked:
                raise ToolError(f"Access to {url} is blocked in this evaluation.")

        api_key = os.environ.get("TAVILY_API_KEY")
        if not api_key:
            raise PrerequisiteError(
                "TAVILY_API_KEY not set in the environment. "
                "Please set this variable to use the tavily_extract tool."
            )

        async with httpx.AsyncClient(timeout=60) as client:

            @retry(
                wait=wait_exponential_jitter(),
                stop=stop_after_attempt(5) | stop_after_delay(60),
                retry=retry_if_exception(httpx_should_retry),
                before_sleep=log_httpx_retry_attempt("https://api.tavily.com/extract"),
            )
            async def _extract() -> httpx.Response:
                response = await client.post(
                    "https://api.tavily.com/extract",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"urls": url, **api_options},
                )
                response.raise_for_status()
                return response

            try:
                response = await _extract()
            except httpx.HTTPStatusError as ex:
                raise ToolError(
                    f"Tavily Extract failed ({ex.response.status_code}): {ex.response.text}"
                ) from ex
            except RetryError as ex:
                cause = ex.last_attempt.exception()
                raise ToolError(
                    f"Tavily Extract temporarily failed ({type(cause).__name__}). "
                    "You may retry the search."
                ) from ex

        data = response.json()
        results = data.get("results", [])
        failed = data.get("failed_results", [])

        if not results:
            if failed:
                error_msg = failed[0].get("error", "unknown error")
                raise ToolError(f"Could not extract content from {url}: {error_msg}")
            return "No content could be extracted from this URL."

        raw_content = results[0].get("raw_content", "")
        if not raw_content:
            return "No content could be extracted from this URL."
        return f"Source: {url}\n\n{raw_content}"

    return execute

import re
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from inspect_ai._util.content import ContentText
from inspect_ai.tool._tool import ToolError

from inspect_ai.tool._tools._web_search._web_search_provider import SearchProvider

from ._base_http_provider import BaseHttpProvider

# Tavily's `content` field is documented as a short NLP summary/snippet, but
# for some pages (e.g. link-farm/spam pages with no coherent body text) it can
# come back tens of thousands of characters long. Truncate client-side as a
# safety net against blowing up the model's context.
DEFAULT_MAX_RESULT_CONTENT_LENGTH = 2000

# Matches one level of markdown image/link syntax. Text is [^\[\]]* (no nested
# brackets) so applying this repeatedly resolves nested/malformed links
# (e.g. `[[Video 1](url1)](url2)`, seen on some scraped pages) from the
# innermost pair outward.
_MD_IMAGE_RE = re.compile(r"!\[[^\[\]]*\]\([^()]*\)")
_MD_LINK_RE = re.compile(r"\[([^\[\]]*)\]\([^()]*\)")
_BARE_URL_RE = re.compile(r"https?://\S+")
_EMPTY_BRACKETS_RE = re.compile(r"\(\s*\)|\[\s*\]")
_EXTRA_WHITESPACE_RE = re.compile(r"[ \t]{2,}")
_EXTRA_NEWLINES_RE = re.compile(r"\n{3,}")


def strip_markdown_hyperlink(text: str) -> str:
    """Strip markdown link/image markup and bare URLs, keeping visible text.

    Link-farm pages often produce `content` that is mostly hyperlinks; this
    removes that noise (and the URLs themselves) while keeping the actual prose.
    """
    prev = None
    while prev != text:
        prev = text
        text = _MD_IMAGE_RE.sub("", text)
        text = _MD_LINK_RE.sub(r"\1", text)
    text = _BARE_URL_RE.sub("", text)
    text = _EMPTY_BRACKETS_RE.sub("", text)
    text = _EXTRA_WHITESPACE_RE.sub(" ", text)
    text = _EXTRA_NEWLINES_RE.sub("\n\n", text)
    return text.strip()


class TavilyOptions(BaseModel):
    topic: Literal["general", "news", "finance"] | None = None
    search_depth: Literal["basic", "advanced", "fast", "ultra-fast"] | None = None
    chunks_per_source: Literal[1, 2, 3] | None = None
    max_results: int | None = None
    time_range: Literal["day", "week", "month", "year", "d", "w", "m", "y"] | None = None
    start_date: str | None = None
    end_date: str | None = None
    days: int | None = None
    include_answer: bool | Literal["basic", "advanced"] | None = None
    include_raw_content: bool | Literal["markdown", "text"] | None = None
    include_images: bool | None = None
    include_image_descriptions: bool | None = None
    include_favicon: bool | None = None
    include_domains: list[str] | None = None
    exclude_domains: list[str] | None = None
    country: str | None = None
    auto_parameters: bool | None = None
    exact_match: bool | None = None
    include_usage: bool | None = None
    safe_search: bool | None = None
    # max_connections is not a Tavily API option, but an inspect option
    max_connections: int | None = None
    # max_content_length is not a Tavily API option either; it caps each
    # result's `content` field client-side (0 disables truncation)
    max_content_length: int | None = None


class TavilySearchResult(BaseModel):
    title: str
    url: str
    content: str
    score: float
    raw_content: str | None = None


class TavilySearchResponse(BaseModel):
    query: str
    answer: str | None = Field(default=None)
    images: list[object]
    results: list[TavilySearchResult]
    response_time: float


class TavilySearchProvider(BaseHttpProvider):
    """Tavily-specific implementation of HttpSearchProvider."""

    def __init__(self, options: dict[str, Any] | None = None):
        resolved_options = dict(options) if options else {}
        self.max_content_length = resolved_options.pop(
            "max_content_length", DEFAULT_MAX_RESULT_CONTENT_LENGTH
        )
        super().__init__(
            env_key_name="TAVILY_API_KEY",
            api_endpoint="https://api.tavily.com/search",
            provider_name="Tavily",
            concurrency_key="tavily_web_search",
            options=resolved_options,
        )

    def prepare_headers(self, api_key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {api_key}",
        }

    def set_default_options(self, options: dict[str, Any]) -> dict[str, Any]:
        new_options = options.copy()
        new_options.setdefault("include_answer", True)
        return new_options

    async def search(self, query: str) -> ContentText | None:
        """Execute a search, converting query-too-long 400s to ToolError."""
        extra: dict[str, Any] = {}
        if '"' in query and "exact_match" not in self.api_options:
            extra["exact_match"] = True
        try:
            return await super().search(query, extra_options=extra)
        except httpx.HTTPStatusError as ex:
            if ex.response.status_code == 400:
                detail = _is_query_too_long_error(ex)
                if detail:
                    raise ToolError(detail) from ex
            raise ToolError(
                f"Tavily search failed ({ex.response.status_code}): {ex.response.text}"
            ) from ex

    def parse_response(self, response_data: dict[str, Any]) -> ContentText | None:
        tavily_search_response = TavilySearchResponse.model_validate(response_data)

        if not tavily_search_response.results and not tavily_search_response.answer:
            return None

        parts: list[str] = []
        if tavily_search_response.answer:
            parts.append(f"AI answer: {tavily_search_response.answer}")

        results_text = "\n\n".join(
            _format_result(i, result, self.max_content_length)
            for i, result in enumerate(tavily_search_response.results, 1)
        )
        parts.append(f"Search results:\n{results_text}")

        return ContentText(text="\n\n".join(parts))


def _format_result(
    index: int, result: TavilySearchResult, max_content_length: int | None
) -> str:
    content = result.content
    if max_content_length and len(content) > max_content_length:
        content = strip_markdown_hyperlink(content)
        if len(content) > max_content_length:
            content = (
                f"{content[:max_content_length]}... "
                f"[truncated from {len(content)} chars]"
            )
    lines = [
        f"[{index}] {result.title}",
        f"    URL: {result.url}",
        f"    Score: {result.score:.4f}",
        f"    Content: {content}",
    ]
    if result.raw_content:
        lines.append(f"    Raw content: {result.raw_content}")
    return "\n".join(lines)


_QUERY_TOO_LONG = "query is too long"


def _is_query_too_long_error(ex: httpx.HTTPStatusError) -> str | None:
    """Check if a Tavily 400 is a query-too-long error.

    Returns the error message if it matches, or None otherwise.
    """
    try:
        body = ex.response.json()
        detail = body.get("detail", {})
        if isinstance(detail, dict):
            message = detail.get("error", "")
        elif isinstance(detail, str):
            message = detail
        else:
            return None
        if _QUERY_TOO_LONG in message.lower():
            return str(message)
    except Exception:
        pass
    return None


def tavily_search_provider(
    in_options: dict[str, object] | None = None,
) -> SearchProvider:
    options = TavilyOptions.model_validate(in_options) if in_options else None
    return TavilySearchProvider(
        options.model_dump(exclude_none=True) if options else None
    ).search

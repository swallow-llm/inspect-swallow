"""browse_comp no longer supports the web_browser provider (Inspect AI removed the tool in 0.3.288)."""

import pytest

from inspect_swallow.browse_comp.browse_comp import (
    DEFAULT_BROWSING_PROVIDERS,
    _reject_web_browser,
    browse_comp,
    browsing_solver,
)


@pytest.mark.parametrize(
    "browsing_providers",
    [None, DEFAULT_BROWSING_PROVIDERS, {"tavily": {"format": "text"}, "web_browser": False}, {"tavily": True}],
)
def test_accepts_configs_without_web_browser(browsing_providers):
    _reject_web_browser(browsing_providers)


@pytest.mark.parametrize("with_browsing", [True, False])
def test_task_rejects_web_browser(with_browsing):
    with pytest.raises(ValueError, match="web_browser is no longer supported"):
        browse_comp(with_browsing=with_browsing, browsing_providers={"tavily": True, "web_browser": True})


def test_solver_rejects_web_browser():
    with pytest.raises(ValueError, match="web_browser is no longer supported"):
        browsing_solver(browsing_providers={"web_browser": True})


def test_tools_package_has_no_web_browser_tool():
    import inspect
    import inspect_swallow.tools as tools

    # tools.web_browser is the subpackage holding tavily_extract, not the removed tool
    assert inspect.ismodule(tools.web_browser)
    assert not hasattr(tools.web_browser, "web_browser")

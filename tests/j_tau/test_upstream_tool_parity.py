"""ツール集合を上流 tau2 と照合するテスト。

inspect_evals の retail 移植では get_item_details が欠けていた。同種の欠落を
機械的に検出するため、各ドメインのツール名が上流と一致することを確認する。

上流は `_vendor/j-tau-bench` 内の英語版ドメイン（sierra 本家と byte 一致すること
を確認済み）を基準にする。`_vendor` が無い環境ではスキップする。
"""

import ast
from pathlib import Path

import pytest

from inspect_swallow.j_tau.airline.tools import all_airline_tools
from inspect_swallow.j_tau.retail.tools import all_retail_tools

VENDOR = Path(__file__).parents[2] / "_vendor" / "j-tau-bench" / "src" / "tau2" / "domains"


def _upstream_tool_names(path: Path) -> set[str]:
    """`@is_tool(...)` が付いたメソッド名を集める。"""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.ClassDef):
            continue
        for fn in node.body:
            if not isinstance(fn, ast.FunctionDef):
                continue
            for dec in fn.decorator_list:
                if isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "is_tool":
                    names.add(fn.name)
    return names


@pytest.mark.parametrize(
    ("domain", "tools"),
    [("airline", all_airline_tools), ("retail", all_retail_tools)],
)
def test_tool_names_match_upstream(domain: str, tools: list) -> None:
    upstream_file = VENDOR / domain / "tools.py"
    if not upstream_file.exists():
        pytest.skip(f"upstream reference not vendored: {upstream_file}")
    upstream = _upstream_tool_names(upstream_file)
    ours = {t.__name__ for t in tools}
    assert ours == upstream, (
        f"{domain}: missing={sorted(upstream - ours)} extra={sorted(ours - upstream)}"
    )

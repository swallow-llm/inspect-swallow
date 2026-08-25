"""`_vendor` に置いた上流リポジトリへの参照とその読み出しヘルパ。"""

import ast
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[2]
UPSTREAM_ROOT = REPO_ROOT / "_vendor" / "tau2-bench"
UPSTREAM_DATA = UPSTREAM_ROOT / "data" / "tau2"
UPSTREAM_DOMAINS = UPSTREAM_ROOT / "src" / "tau2" / "domains"
UPSTREAM_EVALUATOR = UPSTREAM_ROOT / "src" / "tau2" / "evaluator"
INSPECT_EVALS_TAU2 = (
    REPO_ROOT / "_vendor" / "inspect_evals" / "src" / "inspect_evals" / "tau2"
)

requires_upstream = pytest.mark.skipif(
    not UPSTREAM_ROOT.exists(), reason=f"upstream not vendored: {UPSTREAM_ROOT}"
)
requires_inspect_evals = pytest.mark.skipif(
    not INSPECT_EVALS_TAU2.exists(),
    reason=f"inspect_evals not vendored: {INSPECT_EVALS_TAU2}",
)


def upstream_tool_docstrings(relative_paths: list[str]) -> dict[str, str]:
    """上流の `@is_tool` メソッドの docstring を集める。"""
    docstrings: dict[str, str] = {}
    for relative in relative_paths:
        source = (UPSTREAM_DOMAINS / relative).read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.ClassDef):
                continue
            for method in node.body:
                if not isinstance(method, ast.FunctionDef):
                    continue
                if any(
                    isinstance(decorator, ast.Call)
                    and getattr(decorator.func, "id", "") == "is_tool"
                    for decorator in method.decorator_list
                ):
                    docstrings[method.name] = ast.get_docstring(method) or ""
    return docstrings


def upstream_string_assignments(path: Path, function: str) -> dict[str, str]:
    """指定した関数の中で文字列に代入された変数を集める。"""
    values: dict[str, str] = {}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.FunctionDef) or node.name != function:
            continue
        for statement in ast.walk(node):
            if not isinstance(statement, ast.Assign):
                continue
            target = statement.targets[0]
            if not isinstance(target, ast.Name):
                continue
            if isinstance(statement.value, ast.Constant) and isinstance(
                statement.value.value, str
            ):
                values[target.id] = statement.value.value
            elif isinstance(statement.value, ast.JoinedStr):
                values[target.id] = "".join(
                    part.value
                    if isinstance(part, ast.Constant)
                    else "{" + ast.unparse(part.value) + "}"
                    for part in statement.value.values
                )
    return values


def collapse_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def tool_description(docstring: str) -> str:
    """docstring の説明本文だけを空白正規化して返す。"""
    for section in ("Args:", "Returns:", "Raises:"):
        docstring = docstring.split(section)[0]
    return collapse_whitespace(docstring)

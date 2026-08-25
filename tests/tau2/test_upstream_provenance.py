"""同梱リソースが上流 tau2-bench v1.0.1 と一致することの機械的な証明。

データ・ツール名・エージェントに見える説明文・タスク引数を上流と照合する。
`_vendor` が無い環境ではスキップする。
"""

import ast
import inspect
import subprocess
from typing import Callable

import pytest
from _upstream import (
    INSPECT_EVALS_TAU2,
    REPO_ROOT,
    UPSTREAM_DATA,
    UPSTREAM_ROOT,
    requires_inspect_evals,
    requires_upstream,
    tool_description,
    upstream_tool_docstrings,
)

from inspect_swallow.tau2 import tau2_airline, tau2_retail, tau2_telecom
from inspect_swallow.tau2.airline.tools import all_airline_tools
from inspect_swallow.tau2.retail.tools import all_retail_tools
from inspect_swallow.tau2.telecom.tools import all_telecom_agent_tools
from inspect_swallow.tau2.telecom.user_tools import all_telecom_user_tools
from inspect_swallow.tau2.utils import TAU2_DATA_DIR, load_file

DATA_PROVENANCE = [
    ("domains/airline/db.json.gz", "domains/airline/db.json"),
    ("domains/airline/policy.txt", "domains/airline/policy.md"),
    ("domains/airline/split_tasks.json", "domains/airline/split_tasks.json"),
    ("domains/airline/tasks.json", "domains/airline/tasks.json"),
    ("domains/retail/db.json.gz", "domains/retail/db.json"),
    ("domains/retail/policy.txt", "domains/retail/policy.md"),
    ("domains/retail/split_tasks.json", "domains/retail/split_tasks.json"),
    ("domains/retail/tasks.json", "domains/retail/tasks.json"),
    ("domains/telecom/db.toml", "domains/telecom/db.toml"),
    ("domains/telecom/user_db.toml", "domains/telecom/user_db.toml"),
    ("domains/telecom/main_policy.txt", "domains/telecom/main_policy.md"),
    (
        "domains/telecom/tech_support_manual.txt",
        "domains/telecom/tech_support_manual.md",
    ),
    (
        "domains/telecom/tech_support_workflow.txt",
        "domains/telecom/tech_support_workflow.md",
    ),
    ("domains/telecom/split_tasks.json", "domains/telecom/split_tasks.json"),
    ("domains/telecom/tasks.json.gz", "domains/telecom/tasks.json"),
    (
        "user_simulator/simulation_guidelines.txt",
        "user_simulator/simulation_guidelines.md",
    ),
    (
        "user_simulator/simulation_guidelines_tools.txt",
        "user_simulator/simulation_guidelines_tools.md",
    ),
]

TOOL_SETS = [
    ("airline", all_airline_tools, ["airline/tools.py"]),
    ("retail", all_retail_tools, ["retail/tools.py"]),
    ("telecom_agent", all_telecom_agent_tools, ["telecom/tools.py"]),
    ("telecom_user", all_telecom_user_tools, ["telecom/user_tools.py"]),
]

STALE_REFERENCES = ["tau2_verified", "tau2-bench-verified", "amazon-agi"]


def _git_grep(term: str, *pathspecs: str) -> list[str]:
    result = subprocess.run(
        ["git", "grep", "-l", "-F", term, "--", *pathspecs],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.split()


@requires_upstream
@pytest.mark.parametrize(("ours", "theirs"), DATA_PROVENANCE)
def test_data_matches_upstream(ours: str, theirs: str) -> None:
    assert load_file(TAU2_DATA_DIR / ours) == load_file(UPSTREAM_DATA / theirs)


@requires_upstream
@pytest.mark.parametrize(("label", "tools", "paths"), TOOL_SETS)
def test_tool_names_match_upstream(
    label: str, tools: list[Callable[[], object]], paths: list[str]
) -> None:
    theirs = set(upstream_tool_docstrings(paths))
    ours = {tool.__name__ for tool in tools}
    assert ours == theirs, (
        f"{label}: missing={sorted(theirs - ours)} extra={sorted(ours - theirs)}"
    )


@requires_upstream
@pytest.mark.parametrize(("label", "tools", "paths"), TOOL_SETS)
def test_tool_docstrings_match_upstream(
    label: str, tools: list[Callable[[], object]], paths: list[str]
) -> None:
    theirs = upstream_tool_docstrings(paths)
    for tool in tools:
        ours = tool().__doc__ or ""
        assert tool_description(ours) == tool_description(theirs[tool.__name__]), (
            f"{label}: {tool.__name__} description drifted from upstream"
        )


@requires_inspect_evals
@pytest.mark.parametrize(
    ("task", "name"),
    [
        (tau2_airline, "tau2_airline"),
        (tau2_retail, "tau2_retail"),
        (tau2_telecom, "tau2_telecom"),
    ],
)
def test_task_signature_matches_upstream(
    task: Callable[..., object], name: str
) -> None:
    tree = ast.parse((INSPECT_EVALS_TAU2 / "tau2.py").read_text(encoding="utf-8"))
    theirs = {
        argument.arg
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
        for argument in node.args.args
    }
    ours = set(inspect.signature(task).parameters)
    assert ours == theirs, (
        f"{name}: missing={sorted(theirs - ours)} extra={sorted(ours - theirs)}"
    )


@pytest.mark.parametrize("term", STALE_REFERENCES)
def test_no_stale_references(term: str) -> None:
    hits = _git_grep(term, ".", ":!references")
    assert hits == [], f"'{term}' still appears in: {hits}"


def test_module_paths_are_rewritten() -> None:
    hits = _git_grep("inspect_evals.tau2", "src/inspect_swallow/tau2")
    assert hits == [], f"unrewritten imports in: {hits}"


@requires_upstream
def test_upstream_is_pinned_to_v101() -> None:
    described = subprocess.run(
        ["git", "describe", "--tags"],
        cwd=UPSTREAM_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert described.stdout.strip() == "v1.0.1"

"""正解操作の再生テスト。

`get_expected_db` が握り潰す例外の数と種類を固定する。
"""

import ast
from contextvars import copy_context
from pathlib import Path
from typing import Any, Callable, Iterator

from inspect_ai.tool import ToolError
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store

from inspect_swallow.tau2.airline.AirlineAgentTools import AirlineAgentTools
from inspect_swallow.tau2.airline.dataset import read_dataset as read_airline_dataset
from inspect_swallow.tau2.common import scorer as common_scorer
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.data_model.tasks import Action
from inspect_swallow.tau2.retail.dataset import read_dataset as read_retail_dataset
from inspect_swallow.tau2.retail.RetailAgentTools import RetailAgentTools

NON_DATABASE_ACTIONS = {"calculate", "transfer_to_human_agents"}

EXPECTED_TOOL_ERRORS = 18

DOMAINS: list[tuple[str, Callable[..., Any], str, Any]] = [
    ("airline", read_airline_dataset, "AirlineAgent", AirlineAgentTools),
    ("retail", read_retail_dataset, "RetailAgent", RetailAgentTools),
]


def _gold_actions(
    read_dataset: Callable[..., Any], instance: str
) -> Iterator[tuple[str, list[Action]]]:
    for sample in read_dataset(instance, shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        yield str(sample.id), criteria.actions or []


def _replay(tools_class: Any, instance: str, actions: list[Action]) -> list[str]:
    """正解操作を専用ストアで再生し、捕まえた ToolError を返す。"""

    def run() -> list[str]:
        init_subtask_store(Store())
        tools = tools_class(instance=instance)
        tools.initialize()
        tool_errors: list[str] = []
        for action in actions:
            if action.name in NON_DATABASE_ACTIONS:
                continue
            try:
                tools.__getattribute__(action.name)(**action.arguments)
            except ToolError as error:
                tool_errors.append(f"{action.name}: {error}")
        return tool_errors

    return copy_context().run(run)


def test_gold_replay_only_swallows_tool_errors() -> None:
    tree = ast.parse(Path(common_scorer.__file__).read_text(encoding="utf-8"))
    handlers = [
        handler
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "replay_actions_into_fresh_db"
        for handler in ast.walk(node)
        if isinstance(handler, ast.ExceptHandler)
    ]
    assert [
        ast.unparse(handler.type) if handler.type else "bare" for handler in handlers
    ] == ["ToolError"]


def test_gold_replay_exception_count() -> None:
    total = 0
    for domain, read_dataset, instance, tools_class in DOMAINS:
        for task_id, actions in _gold_actions(read_dataset, instance):
            total += len(_replay(tools_class, f"gold_{domain}_{task_id}", actions))
    assert total == EXPECTED_TOOL_ERRORS

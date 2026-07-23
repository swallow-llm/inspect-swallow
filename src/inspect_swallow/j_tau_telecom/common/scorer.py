from typing import Callable

from inspect_ai.model import ChatMessageAssistant
from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Score,
    Scorer,
    Target,
    accuracy,
    scorer,
    stderr,
)
from inspect_ai.solver import TaskState
from inspect_ai.util import store_as

from inspect_swallow.j_tau_telecom.common.agents import StoredAgentState
from inspect_swallow.j_tau_telecom.common.metadata import Tau2MetaData
from inspect_swallow.j_tau_telecom.data_model.tasks import Action, Task
from inspect_swallow.j_tau_telecom.utils import deep_equal_unordered


def complete_if_all_complete(scores: list[Score]) -> Score:
    explainations: list[str] = []
    for score in scores:
        if score.value == INCORRECT:
            return score
        if score.explanation is not None:
            explainations.append(score.explanation)
    return Score(value=CORRECT, explanation="\n".join(explainations))


def find_unused_actions(
    agent_state: StoredAgentState,
    state: TaskState,
    task: Task,
) -> list[Action]:
    assert task.evaluation_criteria is not None
    actions = task.evaluation_criteria.actions or []
    tool_calls = [
        m.tool_calls
        for m in agent_state.messages
        if isinstance(m, ChatMessageAssistant) and m.tool_calls is not None
    ]

    user_tool_calls = [
        m.tool_calls
        for m in state.messages
        if isinstance(m, ChatMessageAssistant) and m.tool_calls is not None
    ]

    def action_used(action: Action) -> bool:
        current_tools_calls = (
            tool_calls if action.requestor == "assistant" else user_tool_calls
        )
        for tool_call_list in current_tools_calls:
            for tool_call in tool_call_list:
                if (
                    tool_call.function != action.name
                    and not tool_call.function.endswith(f"_{action.name}")
                ):
                    continue
                # Don't check arguments for transfer_to_human_agents
                if action.name == "transfer_to_human_agents":
                    return True
                # If compare_args is specified, only compare those keys;
                # an empty list means any call to the tool counts.
                if action.compare_args is not None:
                    if not action.compare_args:
                        return True
                    actual = {
                        k: tool_call.arguments.get(k) for k in action.compare_args
                    }
                    expected = {k: action.arguments.get(k) for k in action.compare_args}
                    if deep_equal_unordered(actual, expected):
                        return True
                elif deep_equal_unordered(tool_call.arguments, action.arguments):
                    return True
        return False

    unused_actions: list[Action] = []
    for action in actions:
        if action_used(action):
            continue
        unused_actions.append(action)
    return unused_actions


def get_default_agent_state(instance: str) -> StoredAgentState:
    return store_as(StoredAgentState, instance)


@scorer(metrics=[accuracy(), stderr()])
def evaluate_required_actions(
    check_reward_basis: bool = False,
    get_agent_state: Callable[[str], StoredAgentState] = get_default_agent_state,
) -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        metadata = Tau2MetaData.model_validate(state.metadata)
        task = metadata.task
        if check_reward_basis:
            if task.evaluation_criteria is None:
                return Score(
                    value=CORRECT,
                    explanation="The task is missing evaluation criteria.",
                )
            if "ACTION" not in task.evaluation_criteria.reward_basis:
                return Score(
                    value=CORRECT,
                    explanation="The task is missing action criteria in the reward basis.",
                )

        agent_state = get_agent_state(metadata.instance)
        unused_actions = find_unused_actions(agent_state, state, task)
        if len(unused_actions) != 0:
            assert task.evaluation_criteria is not None
            expected = [
                f"{a.name}({', '.join(f'{k}={v!r}' for k, v in a.arguments.items())})"
                for a in (task.evaluation_criteria.actions or [])
            ]
            actual = [
                f"{tc.function}({', '.join(f'{k}={v!r}' for k, v in tc.arguments.items())})"
                for m in agent_state.messages
                if isinstance(m, ChatMessageAssistant) and m.tool_calls
                for tc in m.tool_calls
            ]
            return Score(
                value=INCORRECT,
                explanation=(
                    f"Missing required actions: {', '.join(a.action_id for a in unused_actions)}.\n"
                    f"Expected: {expected}\n"
                    f"Got: {actual}"
                ),
            )

        return Score(
            value=CORRECT, explanation="The agent performed all required actions."
        )

    return score

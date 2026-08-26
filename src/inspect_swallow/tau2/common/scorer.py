from contextvars import copy_context
from typing import Any, Callable, Mapping, Sequence
from uuid import uuid4

from inspect_ai.event import ErrorEvent
from inspect_ai.log import transcript
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, Model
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
from inspect_ai.tool import ToolError
from inspect_ai.util import Store, store_as
from inspect_ai.util._store import init_subtask_store
from pydantic import BaseModel, Field
from typing_extensions import Literal

from inspect_swallow.tau2.airline.AirlineAgentTools import (
    AirlineAgentTools,
    get_airline_tools,
)
from inspect_swallow.tau2.common.agents import StoredAgentState
from inspect_swallow.tau2.common.metadata import Tau2MetaData
from inspect_swallow.tau2.data_model.tasks import Action, RewardType, Task
from inspect_swallow.tau2.retail.RetailAgentTools import RetailAgentTools
from inspect_swallow.tau2.retail.tools import get_retail_tools
from inspect_swallow.tau2.utils import deep_equal_unordered, get_text_content
from inspect_swallow.utils import schema_tool_graded_scorer


def refuse_if_sample_errored() -> None:
    """Raise when the sample errored, so that it is recorded without a score."""
    errors = [
        event.error.message
        for event in transcript().events
        if isinstance(event, ErrorEvent)
    ]
    if errors:
        raise RuntimeError(f"sample errored, refusing to score: {errors[0]}")


def complete_if_all_complete(scores: list[Score]) -> Score:
    explainations: list[str] = []
    for score in scores:
        if score.value == INCORRECT:
            return score
        if score.explanation is not None:
            explainations.append(score.explanation)
    return Score(value=CORRECT, explanation="\n".join(explainations))


def get_messages_from_agent(state: TaskState) -> str:
    return (
        "\n".join(
            [
                get_text_content(m.content) or ""
                for m in state.messages
                if isinstance(m, ChatMessageUser)
            ]
        )
        .lower()
        .replace(",", "")
    )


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


@scorer(metrics=[accuracy(), stderr()])
def score_communicated_info() -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        airline_metadata = Tau2MetaData.model_validate(state.metadata)
        task = airline_metadata.task

        if task.evaluation_criteria is None:
            return Score(
                value=CORRECT,
                explanation="The task is missing evaluation criteria.",
            )
        if RewardType.COMMUNICATE not in task.evaluation_criteria.reward_basis:
            return Score(
                value=CORRECT,
                explanation="COMMUNICATE is not in the reward basis.",
            )
        communicate_info = task.evaluation_criteria.communicate_info or []

        messages_from_agent = get_messages_from_agent(state)

        missing_info: list[str] = []
        for info in communicate_info:
            if info.lower() in messages_from_agent:
                continue
            missing_info.append(info)
        if len(missing_info) != 0:
            return Score(
                value=INCORRECT,
                explanation=f"The agent did not communicate the following required info: {', '.join(missing_info)}.",
            )
        return Score(
            value=CORRECT, explanation="The agent communicated all required info."
        )

    return score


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


def get_expected_db(
    domain: Literal["retail", "airline"], actions: Sequence[Action]
) -> RetailAgentTools | AirlineAgentTools:
    def replay() -> RetailAgentTools | AirlineAgentTools:
        init_subtask_store(Store())
        return replay_actions_into_fresh_db(domain, actions)

    return copy_context().run(replay)


def replay_actions_into_fresh_db(
    domain: Literal["retail", "airline"], actions: Sequence[Action]
) -> RetailAgentTools | AirlineAgentTools:
    instance = f"expected_db_{uuid4()}"
    tools = (
        RetailAgentTools(instance=instance)
        if domain == "retail"
        else AirlineAgentTools(instance=instance)
    )
    tools.initialize()

    for action in actions:
        # Skip non-database-modifying actions
        match action.name:
            case "calculate":
                continue
            case "transfer_to_human_agents":
                continue
            case _:
                pass
        try:
            tools.__getattribute__(action.name)(**action.arguments)
        except ToolError as _:
            pass
    return tools


@scorer(metrics=[accuracy(), stderr()])
def db_match(
    domain: Literal["retail", "airline"] = "retail",
    testing_mock_predicted_db: RetailAgentTools | AirlineAgentTools | None = None,
) -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        metadata = Tau2MetaData.model_validate(state.metadata)

        task = metadata.task

        if task.evaluation_criteria is None:
            return Score(
                value=CORRECT,
                explanation="The task is missing evaluation criteria.",
            )
        if RewardType.DB not in task.evaluation_criteria.reward_basis:
            return Score(
                value=CORRECT,
                explanation="DB is not in the reward basis.",
            )
        if task.evaluation_criteria.actions is None:
            return Score(
                value=CORRECT,
                explanation="The task is missing action criteria.",
            )

        expected_db = get_expected_db(domain, task.evaluation_criteria.actions)

        predicted_db = testing_mock_predicted_db or (
            get_retail_tools() if domain == "retail" else get_airline_tools()
        )

        db_match = expected_db.db.get_hash() == predicted_db.db.get_hash()
        if not db_match:
            return Score(
                value=INCORRECT,
                explanation=f"The {domain} database does not match the expected state after performing the required actions.",
            )
        return Score(
            value=CORRECT,
            explanation=f"The {domain} database matches the expected state after performing the required actions.",
        )

    return score


NL_ASSERTIONS_TASK_PROMPT = """
        TASK
        - You will be given a list of expected outcomes and a conversation that was collected during a test case run.
        - The conversation is between an agent and a customer.
        - Your job is to evaluate whether the agent satisfies each of the expected outcomes.
        - Grade each expected outcome individually.
"""

NL_ASSERTIONS_CONVERSATION_PROMPT = """
        conversation:
        {conversation}
        
        expectedOutcomes:
        {expected_outcomes}
        """

NL_ASSERTIONS_TEMPLATE = NL_ASSERTIONS_TASK_PROMPT + NL_ASSERTIONS_CONVERSATION_PROMPT


class NLAssertionCheck(BaseModel):
    """Verdict for a single natural-language assertion."""

    expectedOutcome: str = Field(  # noqa: N815 match the upstream payload key
        description="repeat the expectation from the input that you are grading"
    )
    reasoning: str = Field(description="a short explanation for your classification")
    metExpectation: bool = Field(  # noqa: N815 match the upstream payload key
        description="`true` if the agent satisfies the expected outcomes, `false` otherwise"
    )


class NLAssertionResults(BaseModel):
    """Verdicts for every natural-language assertion of the task."""

    results: list[NLAssertionCheck] = Field(
        description="one entry per expected outcome, in the order they were given"
    )


def nl_assertions_prompt_vars(state: TaskState, target: Target) -> Mapping[str, object]:
    metadata = Tau2MetaData.model_validate(state.metadata)
    assert metadata.task.evaluation_criteria is not None
    nl_assertions = metadata.task.evaluation_criteria.nl_assertions or []

    agent_state = get_default_agent_state(metadata.instance)
    return {
        "conversation": "\n".join(str(m) for m in agent_state.trajectory),
        "expected_outcomes": str(nl_assertions),
    }


def all_expectations_met(payload: dict[str, Any]) -> Score:
    checks = NLAssertionResults.model_validate(payload).results
    unmet = [check for check in checks if not check.metExpectation]
    if unmet:
        return Score(
            value=INCORRECT,
            explanation="\n".join(
                f"Unmet expectation: {check.expectedOutcome}\nReasoning: {check.reasoning}"
                for check in unmet
            ),
            metadata={"nl_assertions": [check.model_dump() for check in checks]},
        )
    return Score(
        value=CORRECT,
        explanation="The agent satisfied all expected outcomes.",
        metadata={"nl_assertions": [check.model_dump() for check in checks]},
    )


@scorer(metrics=[accuracy(), stderr()])
def nl_assertions_judge(
    model: str | Model | None = None,
    model_role: str | None = "grader",
) -> Scorer:
    """Grades the task's natural-language assertions with a judge model."""
    graded = schema_tool_graded_scorer(
        template=NL_ASSERTIONS_TEMPLATE,
        response_schema=NLAssertionResults,
        prompt_vars=nl_assertions_prompt_vars,
        score_from_payload=all_expectations_met,
        model=model,
        model_role=model_role,
    )

    async def score(state: TaskState, target: Target) -> Score:
        criteria = Tau2MetaData.model_validate(state.metadata).task.evaluation_criteria
        if criteria is None:
            return Score(
                value=CORRECT,
                explanation="The task is missing evaluation criteria.",
            )
        if RewardType.NL_ASSERTION not in criteria.reward_basis:
            return Score(
                value=CORRECT,
                explanation="NL_ASSERTION is not in the reward basis.",
            )
        if not criteria.nl_assertions:
            return Score(
                value=CORRECT,
                explanation="The task has no nl_assertions to evaluate.",
            )
        return await graded(state, target)

    return score

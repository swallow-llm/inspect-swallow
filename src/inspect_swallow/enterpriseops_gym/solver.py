"""Solver for EnterpriseOps-Gym v1.1 using Inspect's ReAct agent."""

from inspect_ai.agent import AgentState, react
from inspect_ai.model import CompactionEdit
from inspect_ai.solver import Generate, Solver, TaskState, solver

from inspect_swallow.enterpriseops_gym.environment import initialize_environment


@solver
def enterpriseops_solver() -> Solver:
    """Initialize the sandbox MCP server and run a ReAct loop with the domain MCP tools.

    Usage:
        Task(dataset=..., solver=enterpriseops_solver(), scorer=...)

    Returns:
        Inspect Solver running react(prompt=None, submit=False) with CompactionEdit.
    """

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        del generate
        tools = await initialize_environment(state)
        agent = react(
            prompt=None,
            submit=False,
            tools=tools,
            compaction=CompactionEdit(
                threshold=0.9,
                keep_thinking_turns=1,
                keep_tool_uses=5,
                keep_tool_inputs=True,
            ),
        )
        agent_state = AgentState(messages=state.messages) # agent_state gets [system, user prompt] as the initial messages
        try:
            agent_state = await agent(agent_state)
        finally:
            state.messages = agent_state.messages
            if agent_state.output:
                state.output = agent_state.output
        return state

    return solve

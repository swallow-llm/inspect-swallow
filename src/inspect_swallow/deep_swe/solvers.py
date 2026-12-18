"""DeepSWE agent and sandbox setup."""

from textwrap import dedent

from inspect_ai.agent import Agent, agent, react
from inspect_ai.model import CompactionStrategy
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.tool import bash_session, python, text_editor, update_plan
from inspect_ai.util import sandbox

DEFAULT_TOOL_TIMEOUT = 210

GIT_IDENTITY = (
    ("user.name", "DeepSWE Agent"),
    ("user.email", "deepswe-agent@example.invalid"),
)


@solver
def configure_git_identity() -> Solver:
    """Configure a commit identity in the task sandbox before the agent runs."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:  # noqa: ARG001
        for key, value in GIT_IDENTITY:
            result = await sandbox().exec(["git", "config", "--global", key, value])
            if result.returncode != 0:
                raise RuntimeError(
                    f"Could not configure git {key}: {result.stderr.strip()}"
                )
        return state

    return solve


DEEPSWE_PROMPT = dedent("""
    You are an expert software engineer working in a repository that is
    already checked out in the current working directory. You will be
    given a software engineering task to complete.

    Follow the task instructions, including any branch instructions.
    Commit all final changes, including new files, before submitting.
    Only committed changes are included in the patch used for grading.
    Once you are done, use your submit tool.
    """)


@agent
def deepswe_agent(
    tool_timeout: int = DEFAULT_TOOL_TIMEOUT,
    compaction: CompactionStrategy | None = None,
) -> Agent:
    return react(
        description="Software engineering agent with python, bash_session, text_editor and update_plan tools",
        prompt=DEEPSWE_PROMPT,
        tools=[
            python(timeout=tool_timeout),
            bash_session(timeout=tool_timeout),
            text_editor(timeout=tool_timeout),
            update_plan(),
        ],
        compaction=compaction,
    )

"""DeepSWE agent and sandbox setup."""

from textwrap import dedent

from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import sandbox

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

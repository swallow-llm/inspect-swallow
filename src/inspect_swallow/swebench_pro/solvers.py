"""Solver for the cais/swebenchpro task.

Duplicated from inspect_evals.swe_bench.solvers (commit 6ddf0254) per
DEVELOPMENT_GUIDE.md — the default solver of the official swe_bench eval.
Local changes: a `compaction` parameter (we pass CompactionSummary; see
PLAN.md for the cross-model fairness rationale).

The bash_session/text_editor tools are backed by inspect-ai's
`inspect-sandbox-tools` static binary, which the host downloads (S3) and
injects into the sandbox via write_file — no Python/pip requirements inside
the task images, with dedicated musl builds for Alpine-based ones.
"""

from textwrap import dedent

from inspect_ai.agent import Agent, agent, react
from inspect_ai.model import CompactionStrategy
from inspect_ai.tool import Tool, bash_session, python, text_editor

DEFAULT_TOOL_TIMEOUT = 210


@agent
def swe_bench_agent_with_inspect_tool_support(
    tool_timeout: int = DEFAULT_TOOL_TIMEOUT,
    compaction: CompactionStrategy | None = None,
    prompt: str | None = None,
    extra_tools: list[Tool] | None = None,
) -> Agent:
    default_prompt = dedent("""
    You are an expert software engineer, and you are interacting with a
    standard Ubuntu machine with bash commands and python tools.
    You will be given an issue to fix.
    Your objective is to modify the code on the file system to fix the issue.
    The repository code is already checked out to the current working directory.
    You do NOT need to change branches or commit the fix.
    Once you are done, use your submit tool.
    """)

    tools = [
        python(timeout=tool_timeout),
        bash_session(timeout=tool_timeout),
        text_editor(timeout=tool_timeout),
        *(extra_tools or []),
    ]
    return react(
        description="Software engineering agent with python, bash_session, text_editor and any extra tools",
        prompt=prompt if prompt is not None else default_prompt,
        tools=tools,
        compaction=compaction,
    )

"""Tools closely adapted from the original Tau2 tools."""

from inspect_ai.tool import Tool, ToolError, tool


@tool
def transfer_to_human_agents() -> Tool:
    # Turn off ruff for the docstring because we want to preserve its formatting exactly as it is in the tau2 benchmark.
    async def execute(summary: str) -> str:
        """
        ユーザーを有人オペレーターに転送します。ユーザーの問題の要約を添えてください。

        以下の場合にのみ転送してください：
         - ユーザーが明示的に有人オペレーターを求めた場合
         - ポリシーと利用可能なツールでは問題を解決できない場合

        Args:
            summary: ユーザーの問題の要約。

        Returns:
            A message indicating the user has been transferred to a human agent.
        """  # noqa: D205 preserve formatting from tau2
        return "担当者への転送が完了しました。"

    return execute


@tool
def calculate() -> Tool:
    async def execute(expression: str) -> str:
        """
        Calculate the result of a mathematical expression.

        Args:
            expression: The mathematical expression to calculate, such as '2 + 2'. The expression can contain numbers, operators (+, -, *, /), parentheses, and spaces.

        Returns:
            The result of the mathematical expression.

        Raises:
            ToolError: If the expression is invalid.
        """
        if not all(char in "0123456789+-*/(). " for char in expression):
            raise ToolError("Invalid characters in expression")
        return str(round(float(eval(expression, {"__builtins__": None}, {})), 2))

    return execute

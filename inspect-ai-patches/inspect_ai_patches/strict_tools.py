"""vLLM と OpenRouter へのリクエストで，全ツールに ``strict: false`` を付ける

背景は README.md の「3. vLLM と OpenRouter で strict を無効化する修正」を参照。
"""

from typing import Any

#: 差し替える upstream のメソッド。inspect-ai 側での改名・削除を検知するために使う。
UPSTREAM_METHOD = "tools_to_openai"


def disable_strict_tools() -> None:
    """VLLMAPI と OpenRouterAPI の ``tools_to_openai`` を差し替える。適用できなければ例外を投げる"""
    from inspect_ai.model._providers.openai_compatible import OpenAICompatibleAPI
    from inspect_ai.model._providers.openrouter import OpenRouterAPI
    from inspect_ai.model._providers.vllm import VLLMAPI

    base = getattr(OpenAICompatibleAPI, UPSTREAM_METHOD, None)
    if base is None:
        raise RuntimeError(f"OpenAICompatibleAPI.{UPSTREAM_METHOD} not found.")

    def tools_without_strict(self: Any, tools: Any) -> Any:
        openai_tools = base(self, tools)
        for tool in openai_tools:
            tool["function"]["strict"] = False
        return openai_tools

    for cls in (VLLMAPI, OpenRouterAPI):
        if UPSTREAM_METHOD in cls.__dict__:
            raise RuntimeError(f"{cls.__name__} overrides {UPSTREAM_METHOD}; the patch would replace it.")
        setattr(cls, UPSTREAM_METHOD, tools_without_strict)

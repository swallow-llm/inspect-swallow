"""vLLM サーバの max_model_len がコンテキスト圧縮のしきい値に反映されるよう，登録を task 初期化時に早める

背景は README.md の「3. vLLM のコンテキスト長をコンテキスト圧縮に反映させる修正」を参照。
"""

import logging

from inspect_ai.hooks import Hooks, TaskStart, hooks
from inspect_ai.model import get_model

logger = logging.getLogger(__name__)

#: 呼び出す upstream のメソッド。inspect-ai 側での改名・削除を検知するために使う。
UPSTREAM_HOOK = "_ensure_server_started"


def check_vllm_context_window() -> None:
    """upstream のメソッドがあるか確かめる。なければ例外を投げ，``_guard`` が評価を止める"""
    from inspect_ai.model._providers.vllm import VLLMAPI

    if getattr(VLLMAPI, UPSTREAM_HOOK, None) is None:
        raise RuntimeError(
            f"VLLMAPI.{UPSTREAM_HOOK} not found. Samples started at the beginning of the eval "
            f"may resolve compaction thresholds from the catalog instead of the server's "
            f"max_model_len. Update inspect_ai_patches/vllm_context_window.py to match the "
            f"current inspect-ai implementation."
        )


@hooks(
    name="vllm_context_window",
    description="Register the vLLM server's max_model_len before compaction thresholds are resolved",
)
class VLLMContextWindowHook(Hooks):
    async def on_task_start(self, data: TaskStart) -> None:
        # タスクのメインモデルだけが対象。compaction を使うのはメインの agent のみ。
        if not data.spec.model.startswith("vllm/"):
            return

        from inspect_ai.model._providers.vllm import VLLMAPI

        api = get_model().api
        if isinstance(api, VLLMAPI):
            await getattr(api, UPSTREAM_HOOK)()

"""パッチの適用に失敗したら評価を止める。止められなければ警告し続ける

- 失敗したら error を出し，残りのパッチの適用は続ける
- 評価の開始時（on_run_start）に例外を投げて Inspect AI を止める
- それでも止まらなかった場合に備えて，サンプルの開始ごとに警告する
"""

import importlib
import logging

from inspect_ai.hooks import Hooks, RunStart, SampleStart, hooks

logger = logging.getLogger(__name__)

#: 適用に失敗したパッチ名と理由
_failures: dict[str, str] = {}


class PatchFailure(BaseException):
    """パッチの適用失敗で評価を止めるための例外

    Inspect AI は hook が投げた ``Exception`` を警告に変えて握りつぶすので，
    ``BaseException`` を継承して評価まで伝わるようにする。
    """


def apply(module: str, function: str) -> None:
    """``inspect_ai_patches.<module>.<function>()`` を呼んでパッチを適用する

    upstream の改名などで import や適用に失敗したら，記録して error を出す。例外は投げない。
    """
    try:
        getattr(importlib.import_module(f"{__package__}.{module}"), function)()
    except Exception as ex:
        _failures[module] = f"{type(ex).__name__}: {ex}"
        logger.error(f"inspect_ai_patches: failed to apply {module}: {_failures[module]}")


def _failure_message() -> str:
    reasons = "\n".join(f"- {module}: {reason}" for module, reason in _failures.items())
    return (
        "inspect_ai_patches could not apply the following patches. Update inspect_ai_patches "
        f"to match the current inspect-ai implementation.\n{reasons}"
    )


@hooks(name="patch_guard", description="Stop the eval if any inspect_ai_patches patch failed")
class PatchGuard(Hooks):
    def enabled(self) -> bool:
        return bool(_failures)

    async def on_run_start(self, data: RunStart) -> None:
        raise PatchFailure(_failure_message())

    async def on_sample_start(self, data: SampleStart) -> None:
        logger.warning(_failure_message())

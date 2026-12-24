"""OpenRouter モデルのモデル情報（コンテキスト長）を Inspect AI に登録する

登録内容は同ディレクトリの `model_info.json`。更新方法は README.md を参照。
"""

import json
import logging
from pathlib import Path
from typing import Any

from inspect_ai.model import ModelInfo, get_model_info, set_model_info

MODEL_INFO_PATH = Path(__file__).parent / "model_info.json"

logger = logging.getLogger(__name__)


def register_openrouter_model_info(path: Path = MODEL_INFO_PATH) -> int:
    """Inspect AI がコンテキスト長を知らない OpenRouter モデルの context_length を登録する

    Inspect AI 内蔵DBにコンテキスト長がある場合は、そちらのほうが情報が多いので上書きしない。
    モデル情報はあるがコンテキスト長だけ欠けている場合は、既存の情報を保ったまま補う。

    Returns:
        登録したモデル数
    """
    with path.open(encoding="utf-8") as f:
        openrouter_models: dict[str, dict[str, Any]] = json.load(f)

    registered = 0
    for model_id, openrouter_info in openrouter_models.items():
        context_length = openrouter_info.get("context_length")
        if not context_length:
            continue

        full_name = model_id if model_id.startswith("openrouter/") else f"openrouter/{model_id}"
        known = get_model_info(full_name)

        # input_tokens は明示指定があればその値、なければ context_length を返すので、
        # これが None でなければ Inspect AI はコンテキスト長を知っている
        if known is not None and known.input_tokens is not None:
            continue

        if known is None:
            model_info = ModelInfo(context_length=context_length)
        else:
            # モデル情報はあるがコンテキスト長だけ欠けている場合。
            model_info = known.model_copy(update={"context_length": context_length})

        set_model_info(full_name, model_info)
        registered += 1

    logger.debug(f"Registered context_length for {registered} OpenRouter models")
    return registered

import json
import logging
from pathlib import Path

from inspect_ai.model import ModelInfo, get_model_info, set_model_info

logger = logging.getLogger(__name__)

_MODEL_INFO_PATH = Path(__file__).parent / "assets" / "openrouter_model_info.json"


def register_openrouter_model_info() -> None:
    """Register OpenRouter model metadata from assets/openrouter_model_info.json.

    Only sets context_length for models not already in inspect_ai's built-in DB.
    To refresh the JSON, run:
        python scripts/update_openrouter_model_info.py
    (see README for details)
    """
    if not _MODEL_INFO_PATH.exists():
        logger.warning(f"OpenRouter model info file not found: {_MODEL_INFO_PATH}")
        return

    with _MODEL_INFO_PATH.open() as f:
        data: dict[str, dict] = json.load(f)

    registered = 0
    for model_id, info in data.items():
        full_name = f"openrouter/{model_id}"
        if get_model_info(full_name) is not None:
            continue
        context_length = info.get("context_length")
        if context_length:
            set_model_info(full_name, ModelInfo(context_length=context_length))
            registered += 1

    logger.debug(f"Registered context_length for {registered} OpenRouter models")

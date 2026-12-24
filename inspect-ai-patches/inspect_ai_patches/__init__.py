"""OpenRouter および vLLM 向けのパッチを集めた Inspect AI 拡張

- OpenRouter モデルのモデル情報（コンテキスト長）を Inspect AI に登録する
  （`model_info` 参照）
- vLLM サーバの max_model_len を，タスク初期化時に登録する
  （`vllm_context_window` 参照）
- vLLM と OpenRouter へのリクエストで，全ツールに strict: false を付ける
  （`strict_tools` 参照）

Inspect Eval の実行時に entry point 経由で自動的にロードされる。
機能の詳細と `model_info.json` の更新方法は README.md を参照。
"""

# 適用に失敗したパッチがあれば，_guard が評価を止める（止められなければ警告し続ける）
from ._guard import apply

apply("model_info", "register_openrouter_model_info")
# import 時に @hooks で hook が登録される
apply("vllm_context_window", "check_vllm_context_window")
apply("strict_tools", "disable_strict_tools")

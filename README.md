# Inspect AI 評価ベンチマーク拡張パッケージ Inspect Swallow Private 内部版

Swallowプロジェクトが独自に実装または改変したベンチマークを提供する，Inspect AI の拡張パッケージです．  
本パッケージ Inspect Swallow をインストールすると，Inspect AI で評価できるベンチマーク（Inspect AIのタスク）に `inspect_swallow/*` が追加されます．

## インストール

`pip install git+https://github.com/swallow-llm/inspect-swallow-private.git` です．  

uv の場合は `tool.uv.sources` にこのリポジトリのURLを指定してください．以下に例を示します．  

```
dependencies = [..., "inspect-swallow", ...]

[tool.uv.sources]
inspect-swallow = { git = "https://github.com/swallow-llm/inspect-swallow-private.git" }
```

## 実装したベンチマーク

ベンチマークの説明，評価設定，および実行方法は，各ベンチマークのREADMEを参照してください．

* [SWE] SWE-Bench Pro [inspect_swallow/swebench_pro](./src/inspect_swallow/swebench_pro/)
* [Web検索QA] SimpleQA Verified Web検索対応版 [inspect_swallow/simpleqa_verified](./src/inspect_swallow/simpleqa_verified/)
* [情報検索] BrowseComp Web検索改良版 [inspect_swallow/browse_comp](./src/inspect_swallow/browse_comp/)
* [日本語][Web検索QA] Japanese SimpleQA [inspect_swallow/japanese_simpleqa](./src/inspect_swallow/japanese_simpleqa/)
* [日本語][問い合わせ応対] J-tau Telecom [inspect_swallow/j_tau_telecom](./src/inspect_swallow/j_tau_telecom/)

## 実装予定のベンチマーク

ありません．

## ベンチマークを追加する方法

1. `src/inspect_swallow`直下に、フォルダを追加してその中に`Task`,`Solver`,`Scorer`等を追加していく。
2. `src/inspect_swallow/_registry.py`で追加したベンチマークを登録

実装ガイドも参照してください．Ref. [ベンチマーク実装ガイド](./DEVELOPMENT_GUIDE.md)

---

# 保守運用に関する情報

## OpenRouterモデル情報の更新

Inspect AI では，コンテキスト長さなどのモデル情報を使う（たとえばコンテキスト圧縮）のですが，OpenRouterの場合はモデル情報を自動で取得できません．
そこで本パッケージでは `src/inspect_swallow/assets/openrouter_model_info.json` に OpenRouter のモデル情報を保存しています．  
パッケージをインポートする際に，Inspect AI 内部DBに未登録のモデルを自動的に登録する仕組みです．

Inspect AI コンソールに "Unable to determine context window for openrouter/..." という警告が出ている場合はモデル情報が漏れています．ファイルを更新してください：

```sh
source .env
curl -s https://openrouter.ai/api/v1/models \
-H "Authorization: Bearer $OPENROUTER_API_KEY" \
> src/inspect_swallow/assets/openrouter_model_info.json

Inspect AI コンソールに "Unable to determine context window for openrouter/..." という警告が出ている場合はモデル情報が漏れています．ファイルを更新してください：

```sh
source .env

curl -sf https://openrouter.ai/api/v1/models \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
| jq -S '[.data[]
          | select(.context_length != null)
          | {key: .id, value: {context_length: .context_length}}] | from_entries' \
> src/inspect_swallow/assets/openrouter_model_info.json
```

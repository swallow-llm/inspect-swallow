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

## 実装予定のベンチマーク

* [情報検索] BrowseComp & Web検索改良版
* [Web検索QA] SimpleQA Verified Web検索対応版
* [日本語][Web検索QA] Japanese SimpleQA
* [自動応答ボット] J-tau Telecom

詳細は右のリンクを参照．[Swallowプロジェクト エージェント型タスクで評価するベンチマークの一覧](https://nlp-titech.slack.com/docs/T7EAFSVDY/F0B6PV6T0PK)

## ベンチマークを追加する方法

1. `src/inspect_swallow`直下に、フォルダを追加してその中に`Task`,`Solver`,`Scorer`等を追加していく。
2. `src/inspect_swallow/_registry.py`で追加したベンチマークを登録

## 各ベンチマーク評価コマンド実行例

### browse_comp


```sh
inspect eval inspect_swallow/browse_comp \
  --model openrouter/openai/gpt-oss-20b \
  --limit 5 \
  -T with_browsing=true \
  --sandbox daytona \
  --max-connections 1
```


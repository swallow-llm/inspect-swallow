# Inspect AI 評価ベンチマーク拡張パッケージ Inspect Swallow Private 内部版

Swallowプロジェクトが独自に実装または改変したベンチマークを提供する，Inspect AI の拡張パッケージです．  
本パッケージ Inspect Swallow をインストールすると，Inspect AI で評価できるベンチマーク（Inspect AIのタスク）に `inspect_swallow/*` が追加されます．

## インストール

pip の場合は以下のとおりです．

```sh
pip install \
  git+https://github.com/swallow-llm/inspect-sandboxes-swallow.git \
  git+https://github.com/swallow-llm/inspect-swallow-private.git
```


uv の場合は `tool.uv.sources` にこのリポジトリのURLを指定してください．  
このとき inspect-sandboxes についても独自のforkを参照するように変更してください．    
以下に例を示します．  

```toml
dependencies = [..., "inspect-swallow", "inspect-sandboxes", ...]

[tool.uv.sources]
inspect-swallow = { git = "https://github.com/swallow-llm/inspect-swallow-private.git" }
inspect-sandboxes = { git = "https://github.com/swallow-llm/inspect-sandboxes-swallow.git" }
```

inspect-sanboxes はPRを出してマージされましたので，v0.4.0 の次バージョンが出たら，独自forkの参照は削除してよいです．Ref. [Releases](https://github.com/meridianlabs-ai/inspect_sandboxes/releases)

## 実装予定のベンチマーク

* [SWE] SWE-Bench Pro
* [情報検索] BrowseComp & Web検索改良版
* [Web検索QA] SimpleQA Verified Web検索対応版
* [日本語][Web検索QA] Japanese SimpleQA
* [日本語][自動応答ボット] J-tau Telecom

詳細は右のリンクを参照．[Swallowプロジェクト エージェント型タスクで評価するベンチマークの一覧](https://nlp-titech.slack.com/docs/T7EAFSVDY/F0B6PV6T0PK)

## ベンチマークを追加する方法

1. `src/inspect_swallow`直下に、フォルダを追加してその中に`Task`,`Solver`,`Scorer`等を追加していく。
2. `src/inspect_swallow/_registry.py`で追加したベンチマークを登録

実装ガイドも参照してください．Ref. [ベンチマーク実装ガイド](./DEVELOPMENT_GUIDE.md)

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
```

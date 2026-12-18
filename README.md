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
* [SWE] DeepSWE v1.1 [inspect_swallow/deepswe_v1_1](./src/inspect_swallow/deep_swe/)
* [Web検索QA] SimpleQA Verified Web検索対応版 [inspect_swallow/simpleqa_verified](./src/inspect_swallow/simpleqa_verified/)
* [情報検索] BrowseComp Web検索改良版 [inspect_swallow/browse_comp](./src/inspect_swallow/browse_comp/)
* [問い合わせ応対] tau2-bench Airline/Retail/Telecom [inspect_swallow/tau2_{airline, retail, telecom}](./src/inspect_swallow/tau2/)
* [知識労働（バックオフィス業務）] EnterpriseOps-Gym v1.1 [inspect_swallow/enterpriseops_gym_v1_1](./src/inspect_swallow/enterpriseops_gym/)

* [日本語][Web検索QA] Japanese SimpleQA [inspect_swallow/japanese_simpleqa](./src/inspect_swallow/japanese_simpleqa/)
* [日本語][問い合わせ応対] J-tau Telecom/Airline/Retail [inspect_swallow/j_tau_{telecom, airline, retail}](./src/inspect_swallow/j_tau/)
* [日本語][マルチターン指示追従] J-MultiChallenge [inspect_swallow/j_multichallenge](./src/inspect_swallow/j_multichallenge)


## ベンチマークを追加する方法

1. `src/inspect_swallow`直下に、フォルダを追加してその中に`Task`,`Solver`,`Scorer`等を追加していく。
2. `src/inspect_swallow/_registry.py`で追加したベンチマークを登録

実装ガイドも参照してください．Ref. [ベンチマーク実装ガイド](./DEVELOPMENT_GUIDE.md)

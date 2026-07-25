# PR

## 要件

### Japanese SimpleQA Web検索対応版

区分：推奨
実装：要実装．SimpleQA Verified Web検索対応版を元にして Inspect Swallow に実装．データセットおよびタスク指示プロンプトのみを差し替えるのが理想的．

### 概要および評価設定

* タスク分類：ニッチ質問応答
* 出典：[三上 and 鈴木, NL266]
* Inspect Swallow タスクID：inspect_swallow/japanese_simpleqa
* タスク詳細：本概要および評価設定をもとにREADME.md を書いてください
* プロンプト：タスク指示およびツール説明を日本語にする．Web検索ツール定義および採点プロンプトは英語のままでよい．
* エージェント：ReAct agent．コンテキスト自動圧縮（直近5回のツール使用を保持）
* Web検索ツール：BrowseComp Web検索改良版 で実装したtoolを流用する．
    * web_search: tavily search API はAIによる回答を無効にする．検索対象の国を日本にする．
        OpenAI API内蔵のWeb検索ツールは使用しない．
    * web_browse: tavily extract API ベースのtoolのみを使う．response format を text にする．extract depth を advanced にする．
* Sandbox：不要
* メッセージ数上限：50
* 正誤判定モデル：GPT-5.4-mini 推論medium
* データセット：https://github.com/pfnet-research/japanese-simpleqa/
* ライセンス：Apache 2.0
* 設問数：1,000問．オリジナル3,000問から1,000問を乱択する．
* 評価尺度：F1 score using LLM-as-a-Judge [Wei+, arXiv24]
* 集計カテゴリ：なし

### 検証

以下のモデル・APIプロバイダ・評価設定を用いて，スコアを測定する．

* GPT-5 (推論medium), OpenAI
* Qwen3-32B (推論off), vLLM

測定できたら [三上 and 鈴木, NL266] 表4 の正解率と比較する．ただし Qwen3-32B Web検索on は "w/ RAG" の結果と比較する．

### 参考資料

事後学習モデル向け評価方法 - ベンチマーク追加の検討（～2026年9月）: Japanese SimpleQA [三上 and 鈴木, NL266]

## 動作検証用コマンド
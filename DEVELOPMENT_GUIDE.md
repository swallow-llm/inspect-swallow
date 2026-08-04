# ベンチマーク実装ガイド

本文書では，Inspect Swallow にベンチマークを実装する，ベンチマークを更新するときのガイドラインを説明する．  
このガイドラインに従って作業することを推奨する．

## 依存関係を簡潔に保つ

依存するパッケージを肥大化させず簡潔にとどめてください．  
特に **inspect-evals, inspect-harborのような評価用パッケージを依存関係に追加しないでください．**  
評価フレームワークである inspect-ai や harbor は依存関係に追加してよいです．

inspect-evals, inspect-harborの実装を改変する場合は，独立して動作する最小限のコードベースを複製してから，カスタマイズしてください．

## READMEを書く

ユーザに向けた説明を書いてください．特に，以下の情報が有益です．

* Task ID（例： `inspect_swallow/browse_comp`）
* 依存するリソース（例：Daytona API Key）
* 実行方法
* カスタマイズできる項目
* デフォルト設定 または 推奨設定
* 動作検証の結果．実行条件，スコア，所見を書くとよい
* 変更点．特に既存の実装を改造した場合は必須

実装済みベンチマークのREADMEを見本にしてください．

## メタ情報を書く

`eval.yaml` にメタ情報を書いて，タスクの `metadata` に渡してください．
Ref. [README](./src/inspect_swallow/browse_comp/)  

## カスタマイズ可能にする

設定をカスタマイズ可能にすることを推奨します．具体的には：
* タスク引数に設定を渡せるようにする
* 推奨設定を，引数がないときのデフォルト値とする
とすることを推奨します．  

具体例として BrowseComp を挙げます．Ref. [README](./src/inspect_swallow/browse_comp/)  
BrowseComp はWebブラウジングツールの挙動を `search_providers, browsing_providers` 引数で完全にカスタマイズ可能にしています．
これらの引数を省略した場合は，デフォルト値になっている推奨設定が適用されます．

## ベンチマークにバージョン番号をつける

Inspect Evals の命名規則に従って `2-C` のようなバージョン番号をつけてください．Ref. [Task Versioning](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/TASK_VERSIONING.md)
バージョン番号は `eval.yaml` に書くことを推奨します．

## パッケージのバージョンを更新する

`pyproject.toml` を編集して inspect-swallow パッケージのバージョンを更新してください．  
ベンチマークを追加または更新したときは，それぞれ 0.1 および 0.01 を加算してください．

## レビューを受ける

Pull Request を出して，AI (Codex, Copilot, Claudeいずれか) および，可能ならば人間のレビューを受けてください．
PRには，追加・変更したベンチマークの概要および，もしあれば動作検証の結果を掲載してください．  
PRには概要が書いてあればよく，仕様などの詳細はベンチマークのREADMEを参照せよ，でよいです．

## AI を活用する

コーディング・デバッグ・テストにはAIを活用してください．  
ただし自明な誤りを犯すこともよくあります．健全な猜疑心をもって付き合うことをおすすめします．
AIに読ませる資料は `./references/` 配下に入れてください．

以上
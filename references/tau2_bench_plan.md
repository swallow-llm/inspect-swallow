# tau2-bench バージョン 4-A

## 作業方針

* [inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2) バージョン 3-Aの実装をベースにとして実装する
* 設問・ツール・gold・DB・ポリシーなどのリソースは [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1` から無改変で取得する．これにより，v1.0.0 で実施された"解けない設問" の大幅な修正を享受する
  * 我々の調査では，依然として解けない設問が airline, retail それぞれ約5問みつかっている。これらは `references/tau2_bench_known_defects.md` に記録するに留めて、独自の修正は行わない。  
* 推論APIでエラーが出たら，採点せずエラーとする = リトライの対象にする
* ツール呼び出しでエラーが生じたら，モデルにエラーを返して対話を継続する仕様を徹底する．あわせて，例外が生じそうな実装の脆弱性を修正する
* inspect_evals/tau2 の既知のバグを修正する

## 変更内容

[inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2) バージョン 3-A に対する変更内容は以下の通りである。

1. `common/agents.py`
    * agent-user loop の中で例外を握りつぶすのをやめて，再送出する
2. `common/agents.py`
    * `GenerateConfig(temperature=0.0)` を外す
3. `telecom/TelecomUserTools.py`
    * `set_apn_settings` の `ValidationError` をToolErrorに変更
4. `common/scorer.py`
    * 発話内容に対する採点 LLM-as-a-Judge (`nl_assertions_judge`) を実装。プロンプトは [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) と同一
5. `common/scorer.py`
    * `get_expected_db` を評価ログ保存対象外とする
6. `retail/RetailAgentTools.py`, `retail/tools.py`
    * 欠落していた `_get_item` / `get_item_details` を追加
7. `{airline,retail,telecom}/scorer.py`
    * `reward_basis` を参照して採点方法を決定
8. `retail/RetailAgentTools.py`
    * `modify_pending_order_items` の商品情報設定バグを修正
9. `common/agents.py`, `common/scorer.py`, `{airline,retail,telecom}/scorer.py`
    * 推論APIで例外が生じた場合は、回答を打ち切り、採点は拒否する。設問は `status=error` かつ score なしと記録して、リトライできるようにする。`message_limit` などの制限抵触については、従来どおり採点する
10. `airline/AirlineAgentTools.py`
    * `flights` / `passengers` / `payment_methods` のスキーマ違反エラーは `ToolError` にしてモデルに返す。
11.  `airline/AirlineAgentTools.py`
    * `_search_direct_flight` の日付引数が 'YYYY-MM-DD' 形式であることを検証する。また `search_onestop_flight` の翌日計算を `date` 型の演算に置き換える

以上
# sierra-research/tau2-bench v1.0.1 の Inspect ネイティブ実装

## 作業内容

* [inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2) の実装をベースに、tau2-bench を Inspect ネイティブで実装する
* 設問・ツール・gold・DB・ポリシーなどのリソースは [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1` から無改変で取得する
* inspect_evals/tau2 の既知のバグを修正する（下記 Phase 2）

## Context

`inspect_evals/tau2` をベースに tau2-bench を Inspect ネイティブへ移植する。
リソースの出所は [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1` に一本化し、
設問・DB・ポリシー・ツール定義・user simulator ガイドラインを**無改変で同梱する**。
我々の判断はデータに一切入れない。

全164問（airline 50 / retail 114）を指示・gold・DB・ポリシー・assertion の突き合わせで監査した。
「指示に忠実に従っても gold に到達できない設問」は9件残るが、上流に修正が存在しないため
`references/tau2_bench_known_defects.md` に記録するに留める。

### 監査で確定した事実

- v1.0.0 / pre-v1.0.1 / v1.0.1 / HEAD で**データファイルは完全一致**。released tag の `v1.0.1` に pin する
- **0.2.1-dev（`c5b2d22`）から v1.0.1 への変更**は **airline/retail の `tasks.json` と `retail/tools.py` のみ**。
  `db.json`・`policy.md`・telecom 一式は無変更、user simulator ガイドラインの差は末尾改行のみ
- v1.0.1 の `retail/tools.py` は `get_item_details` を持ち、実装 (`if item_id in product.variants`) は正しい
- v1.0.1 の gold を全問再生した例外は `ToolError` 18件のみ。`TypeError` は出ない
- v1.0.1 は `reward_basis` をデータで宣言する:
  airline 50問 `[DB, COMMUNICATE]` / retail 112問 `[DB, NL_ASSERTION]`・2問 `[DB]` /
  telecom 2253問 `[ENV_ASSERTION]`・32問 `[ENV_ASSERTION, ACTION]`
- **airline は全50問に `nl_assertions` を持つが `reward_basis` に `NL_ASSERTION` が無く、1問も採点されない**。
  0.2.1-dev も既定値が `[DB, COMMUNICATE]` で同じだった
- **無操作のエージェントが満点になる設問**は airline 23/50・retail 6/114・telecom 0。
  airline の実効レンジは 0.46〜0.90 になる。詳細は `references/tau2_bench_known_defects.md`
  の `## ベンチマーク全体の限界`

## 決定事項

- **ドメイン**: airline / retail / telecom の3つ。banking（v1.0.0 で追加）は機構が異なるため対象外。
- **リソース**: `sierra-research/tau2-bench` **`v1.0.1`** から無改変で取得
- **採点**: ドメイン毎のハードコードをやめ、データの `reward_basis` に従う。
- 解けない設問があることを別の文書に記録する。
- **ブランチ**: `feature/j-tau-airline-retail` から切る。main は `nl_assertions_judge` が依存する
  `utils/scorers.py` の `score_from_payload` / `_inline_schema_refs` をまだ持たない。
- **パッケージ名**: `tau2` のままにする
- **追従**: `v1.0.1` に pin し、上流の新リリースには**既定で追従しない**。
  v1.0.1 以降31コミットで3ドメインのデータと `src/tau2/evaluator/` は無変更、4割が Website とスライドで、
  関心は voice と leaderboard のトラック分割に移っている。加えて airline の採点を直すと公開済み
  leaderboard の全スコアが無効になるため、組織的な動機が無い。新リリースは採用を判断するイベントとして扱う
- **先行実装の扱い**: 見落としを避けるため流用せず、全破棄して `inspect_evals/tau2` の複製からやり直す。
  入れる変更は下記チェックリストの11件がすべてで、それ以外は複製のままにする。

## 変更チェックリスト

複製後に入れる変更の全量。各項目に、入ったことを機械的に確認する手段を持たせる。
11件すべてが red → green になることを確認してから Phase 6 に進む。

| # | 対象 | 内容 | 反映確認 |
| --- | --- | --- | --- |
| 1 | `common/agents.py` | `except LimitExceededError: raise` を `except Exception` の前に置く（#9 で `try/except` ごと削除。制限がサンプルを終了させる挙動は維持） | `test_limit_exceeded_propagates()` |
| 2 | `common/agents.py` | `GenerateConfig(temperature=0.0)` の強制を外す | `test_no_temperature_override()` |
| 3 | `telecom/TelecomUserTools.py` | `set_apn_settings` の `ValidationError` 捕捉 | `test_set_apn_settings_rejects_invalid_input()` |
| 4 | `common/scorer.py` | `nl_assertions_judge` を実装。プロンプトは v1.0.1 の `src/tau2/evaluator/evaluator_nl_assertions.py` の逐語 | `test_judge_prompt_matches_upstream()` / `test_nl_assertions_gate()` / `test_all_expectations_met()` |
| 5 | `common/scorer.py` | `get_expected_db` のストア隔離（`copy_context()` + `init_subtask_store(Store())`） | `test_expected_db_does_not_touch_the_sample_store()` / `test_expected_db_isolation_preserves_every_hash()` |
| 6 | `retail/RetailAgentTools.py` + `retail/tools.py` | v1.0.1 の `_get_item` / `get_item_details` を逐語で追加（`src/tau2/domains/retail/tools.py:77` と `:365`） | `test_retail_has_16_tools()` / `test_get_item_details_returns_every_variant()` |
| 7 | `{airline,retail,telecom}/scorer.py` | `reward_basis` 駆動 | `test_scorers_follow_reward_basis()` / `test_reward_basis_distribution()` |
| 8 | `retail/RetailAgentTools.py` | `modify_pending_order_items` の変更ループ内で `variant` を取り直す。上流は検証ループの値が残り、全 item が最後の1件の price / options になる | `test_modify_pending_order_items_keeps_each_variant()` — retail 20・21・36・37・100 で item ごとに正しい価格と仕様が入ること |
| 9 | `common/agents.py` + `common/scorer.py` + `{airline,retail,telecom}/scorer.py` | ループの `try/except` を削除して例外をサンプルに到達させ、`ErrorEvent` が記録されたサンプルは scorer が採点を辞退する（`status=error` / score なし）。`message_limit` などの制限は `SampleLimitEvent` として記録されるので従来どおり採点する | `test_every_error_reaches_the_sample()` / `test_api_error_is_recorded_without_a_score()` / `test_other_error_is_recorded_without_a_score()` / `test_message_limit_is_scored()` / `test_limit_error_from_the_model_is_scored()` |
| 10 | `airline/AirlineAgentTools.py` | `flights` / `passengers` / `payment_methods` を pydantic に変換する5箇所を `_parse_tool_args` に差し替え、`ValidationError` を `ToolError` にしてモデルに返す。宣言型が `list[Model \| dict[str, Any]]` なので inspect_ai の引数検証は中身の足りない dict を通し、上流は例外をすべてモデルに返して継続する（`environment.py` の `get_response`） | `test_malformed_tool_args_raise_tool_error()` / `test_well_formed_tool_args_are_still_parsed()` |
| 11 | `airline/AirlineAgentTools.py` | `_search_direct_flight` の先頭で `date` が 'YYYY-MM-DD' 形式であることを検証し、`search_onestop_flight` の翌日計算 `f"2024-05-{int(date[-2:]) + 1}"` を `date` 演算に置き換える。上流は形式外の日付で `ValueError` をツールの外に出し、月と年もまたげない | `test_malformed_date_raises_tool_error()` / `test_well_formed_date_still_returns_flights()` / `test_next_date_is_zero_padded_and_rolls_over()` |

**このリスト以外は inspect_evals の複製のままにする。**

## 手順

### Phase 0: 破棄

残すのは `references/tau2_bench_plan.md` と `references/tau2_bench_known_defects.md` の2つだけ。

```sh
rm -rf src/inspect_swallow/tau2_verified tests/tau2_verified build
rm -rf debug/run_tau2-verified-smoke.py debug/tau2_verified_analysis \
       debug/tau2-verified-{airline,retail,telecom}_gpt-5.5.yaml logs/tau2-verified-smoke
git checkout -- README.md pyproject.toml src/inspect_swallow/_registry.py uv.lock
```

`debug/tau2-en_*.yaml` と `debug/tau2_analysis/` は EN simulator 探索の成果物なので残す。

### Phase 0b: ブランチとリファレンス

```sh
git switch -c feature/tau2-bench feature/j-tau-airline-retail
git branch -D feature/tau2-bench-verified
```

削除するブランチは `feature/j-tau-airline-retail` と同一コミットを指す重複ラベルで、独自コミットは無い。
`_vendor/tau2-bench` を `v1.0.1` に pin（`_vendor` は gitignored）。

### Phase 1: コード骨格

`_vendor/inspect_evals/src/inspect_evals/tau2/` から `banking/` を除いて
`src/inspect_swallow/tau2/` へ複製し、`inspect_evals.tau2` → `inspect_swallow.tau2` に置換。
`data_model/__init__.py` は inspect_evals に無いので新規に置く。
`load_eval_metadata` → `load_eval_version(Path(__file__).parent / "<domain>")`。
`_registry.py` に3タスクを追加、`pyproject.toml` の `package-data` に `tau2/data/**/*`。

**複製直後に一度コミットする。**以降の差分が変更チェックリストと1対1で対応する状態にする。

### Phase 2: inspect_evals のバグ修正

| 対象 | 修正 |
|---|---|
| `common/agents.py` | `except Exception` の前に `except LimitExceededError: raise` を追加。サンプル単位の制限超過が握り潰されないようにする |
| `common/agents.py` | `get_model(config=GenerateConfig(temperature=0.0))` の強制を外す。推論モデルが temperature を受け付けないため |
| `telecom/TelecomUserTools.py` | `set_apn_settings` の `APNSettings(**apn_settings)` を `try/except ValidationError` で包み、同ファイルの `set_network_mode_preference` と同じ形のツール応答文字列を返す |
| `common/scorer.py` | `get_expected_db` を専用ストアで実行する（`copy_context()` + `init_subtask_store(Store())`）。想定DBがサンプルストアに複製され eval ログを肥大させるため |
| `retail/RetailAgentTools.py` | `modify_pending_order_items` の変更ループ内で `variant = self._get_variant(item.product_id, new_item_id)` を取り直す。上流は検証ループの値が残るため、複数商品を一度に指定すると全 item が最後の1件の price / options になる |

最後の1件は**上流由来のバグ**で、inspect_evals も同じものを引き継いでいる。
正解の再生もエージェントも同じ実装を通るため、修正しても両者の DB は整合したままで、
引数の順序に依存しなくなる。データには手を入れない。

`retail` の `get_item_details` 欠落は Phase 3 で上流をコピーすることで解消する（我々が書かない）。

### Phase 3: 上流のツール定義を反映

`retail/RetailAgentTools.py` に v1.0.1 の `_get_item` と `get_item_details` を、
`retail/tools.py` に `@tool` ラッパを追加して `all_retail_tools` を16個にする。
docstring は上流の `@is_tool` メソッドから逐語で取る。airline のツール定義は 0.2.1-dev から無変更なので触らない。

### Phase 4: データ配置

すべて `_vendor/tau2-bench` `v1.0.1` から取得する。

| 配置先 | 元 | 変換 |
|---|---|---|
| `data/domains/{airline,retail}/{db.json.gz, policy.txt, split_tasks.json, tasks.json}` | `data/tau2/domains/<dom>/` | `db.json` を gzip、`policy.md` を `.txt` に改名 |
| `data/domains/telecom/{db.toml, user_db.toml, main_policy.txt, tech_support_manual.txt, tech_support_workflow.txt, split_tasks.json, tasks.json.gz}` | 同上 | `.md` → `.txt`、`tasks.json` を gzip |
| `data/user_simulator/*.txt` | `data/tau2/user_simulator/` | `.md` → `.txt` |

`_solo` / `_voice` / `audio_difficulty.json` / `task_issues` / `banking_knowledge` は不要。

### Phase 5: 採点を `reward_basis` 駆動にする

`nl_assertions_judge` を実装する。プロンプトは v1.0.1 の `src/tau2/evaluator/evaluator_nl_assertions.py`
から逐語で取る。そのうえで、各 scorer をデータの `reward_basis` に従わせる。

- `db_match` — `DB` を含むとき採点、含まなければ CORRECT
- `score_communicated_info` — `COMMUNICATE` を含むとき採点（既に同じ gate を持つ）
- `nl_assertions_judge` — `NL_ASSERTION` を含み、かつ `nl_assertions` が非空のとき採点
- `evaluate_required_actions` — `ACTION` を含むとき採点（既存の `check_reward_basis` と同じ）
- `env_assertions` — `ENV_ASSERTION` を含むとき採点

結果として airline は DB×COMMUNICATE、retail は DB×NL_ASSERTION、telecom は ENV_ASSERTION(×ACTION) になり、
これは上流の評価構成と一致する。

### Phase 6: タスク定義とドキュメント

`tau2.py` に3タスク（`tau2_airline` / `tau2_retail` / `tau2_telecom`）。
引数は inspect_evals と同じ `shuffle` / `message_limit` / `tasks_file_override` の3つ。
telecom のみ `telecom_initializer()` を solver の先頭に置く。

`eval.yaml` は各ドメインに置き、`version: "4-A"`、`external_assets` に
`sierra-research/tau2-bench` `v1.0.1` を pinned で記載。`arxiv` は tau2-bench の 2506.07982。

## 成果物: 既知の欠陥ドキュメント

`references/tau2_bench_known_defects.md` を参照せよ。

## テスト

`tests/tau2/`。`_vendor` が無い環境ではスキップする。

**出所の保証（上流一致の機械的証明）**

- `test_data_matches_upstream()` — 同梱データの全ファイルが `v1.0.1` とロード後に等価
- `test_tool_docstrings_match_upstream()` — エージェントに見える docstring が上流の `@is_tool` メソッドの docstring と一致。旧実装の説明文が混入したら落ちる
- `test_tool_names_match_upstream()` — 各ドメインのツール集合が上流と一致（`think` を除く）
- `test_task_signature_matches_upstream()` — 3タスクの引数が inspect_evals と一致。J-tau 固有の引数が混入したら落ちる
- `test_no_stale_references()` — `references/` を除くリポジトリ全体に `tau2_verified` / `amazon-agi` /
  `tau2-bench-verified` が出現しない（本書自身が禁止語を含むため除外する）
- `test_gold_replay_exception_count()` — 全問の gold 再生で出る例外が `ToolError` 18件ちょうど。
  `get_expected_db` の except を広げると数が変わって落ちる

**ポリシー適合（データ更新時の検知）**

- `test_policy_conformance()` — 想定DB と gold 引数に対し、無料手荷物枠・同一product かつ在庫あり・
  `exchange` は delivered / `modify`・`cancel` は pending・支払い手段の帰属・ギフトカード残高を検査。
  既知の逸脱（retail 64 の重複 `exchange`）だけを許容リストに置く

**変更チェックリストの反映確認**（各テストは該当の変更を巻き戻すと red になることを確認する）

- `test_limit_exceeded_propagates()` — #1
- `test_no_temperature_override()` — #2。`get_model` に `temperature` が渡っていない
- `test_set_apn_settings_rejects_invalid_input()` — #3
- `test_expected_db_does_not_touch_the_sample_store()` / `test_expected_db_isolation_preserves_every_hash()` — #5
- `test_retail_has_16_tools()` / `test_get_item_details_returns_every_variant()` — #6

**採点構成**

- `test_reward_basis_distribution()` — airline 50問 `[DB, COMMUNICATE]`、retail 112+2、telecom 2253+32（#7）
- `test_scorers_follow_reward_basis()` — `reward_basis` に含まれない採点器がモデルを呼ばずに CORRECT を返す（#7）
- `test_nl_assertions_gate()` / `test_all_expectations_met()` / `test_judge_prompt_matches_upstream()` — #4

**データ整合性**

- `test_db_loads()` / `test_base_split_counts()` — airline 50 / retail 114 / telecom 114
- `test_noop_baseline()` — 各ドメインで「gold に書き込みが無く、`COMMUNICATE` / `NL_ASSERTION` の
  関門も無い」設問数を数え、**airline 23 / retail 6 / telecom 0** と一致すること。
  無操作のエージェントが満点になる設問数で、上流データを差し替えたとき床が動いたら落ちる

## 検証

```bash
uv run pytest tests/tau2 -v

uv run inspect eval inspect_swallow/tau2_retail \
  --model openai/gpt-5.5 --reasoning-effort medium \
  --model-role 'user={model: openai/gpt-5.6-luna, reasoning_effort: medium}' \
  --model-role 'grader={model: openai/gpt-5.4-mini, reasoning_effort: medium}' \
  -T shuffle=false --limit 20 --message-limit 200
```

確認項目：

- 3タスクが登録され、データ一致テストが全ファイルで通ること
- retail の transcript に `get_item_details` が16個目のツールとして提示されていること
- airline のツール説明が上流と逐語一致していること
- eval ログのサイズが想定DBの複製で膨らんでいないこと
- 3ドメインを1エポック実走し、各 README の Evaluation Report に載せる。
  残った失敗が既知欠陥9件と説明可能なエージェントの取りこぼしに限られること

## 非目標

- **`sierra-research/tau2-bench` 以外からのリソース取得** — 一切参照しない
- **banking ドメイン** — 機構が異なるため対象外
- **上流データの改変** — 残存不良9件を含め、我々の判断でデータを書き換えない
- **`reward_basis` の改変** — airline の `nl_assertions` 50問が採点されない件を含め、上流の宣言に従う
- **追加の設問監査** — 164問の精読は完了している。欠陥の掘り直しはしない
- **voice / solo / gym 系**

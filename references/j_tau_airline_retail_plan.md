# J-tau airline / retail の実装

## Context

SB Intuitions が 2026-08-13 に J-tau v0.2.0（commit `567ab58f`, PR #11）を公開し、`airline_ja` / `retail_ja` の2ドメインが追加された。当パッケージには telecom のみ実装済み（PR #2, task version `2-B`）なので、同じ設計思想で残り2ドメインを追加する。

### 調査で判明した、設計を左右する事実

**1. retail は LLM judge が必要。airline は不要。**

- retail / airline は DB 状態の一致だけでなく、エージェントの発話内容も採点する。その採点方法に2世代ある。
- communication check = `communicate_info` の部分文字列一致。nl_assertions = LLM-as-a-Judge。後者は前者の実質的な上位互換で、「拒否すべき」「誤りを検知すべき」など substring では書けない条件を書ける。
- τ / τ² 論文出版時は retail も communication check だった。**τ³-bench 1.0.0（2026-03）で retail だけ nl_assertions に切り替え、communication check を採点から外した**。airline は一貫して communication check。
- J-tau v0.2.0 は τ³ を継承 → `retail_ja` は nl_assertions。inspect_evals は τ² 世代のデータとスコアラーで整合しており → retail は communication check。
- → 本移植は **inspect_evals のコード骨格 + J-tau の τ³ データ**という組み合わせになるので、**スコアラーをデータの世代に合わせる**必要がある。retail = `db_match + nl_assertions_judge`、airline = `db_match + score_communicated_info`。

**2. judge が見るのは会話テキストと tool 出力だけで、tool 呼び出しは見えない。**

- judge に渡るのは trajectory 全体を `f"{role}: {content}"` で連結した文字列。`SystemMessage` は含まれないので policy もユーザー指示も見えない。
- `.content` しか読まないため tool 出力は渡るが**関数名と引数は渡らない**。text と tool_calls の混在は禁止されているので、ツールを呼んだターンは `assistant: None` という行になる。
- → `"Agent upgrades XEHM4B to business."` のような行為系の判定も tool 出力からの間接推定に委ねられている。我々の `TrajectoryMessage.__str__` は形式が既に一致しているので、そのまま join して渡せる（Phase 3b）。

**3. 日本語化するのは agent / user simulator の入力になるものだけ。ただし上流に抜けが2件ある。**

- 日本語化対象: enum リテラル、tool docstring、domain policy、agent system prompt、user simulator guidelines、ツール実行結果。
- 対象外（agent 入力にならないので上流も未翻訳）: DB の `Field(description=...)`、nl_assertions と judge prompt。
- 上流の抜け: (a) `retail_ja` / `airline_ja` の**ツールエラー文がほぼ英語のまま**（retail は33件すべて英語、airline は18件中16件が英語で、`_payment_for_update` の2件だけ日本語）。`environment.get_response` が `f"Error: {e}"` を tool 出力にするので agent 入力である。telecom_ja は24件中23件が日本語。(b) telecom_ja の**user simulator 側 tool docstring 59個が全部英語**（ツール出力は日本語）。
- → **J-tau 完全準拠**とし、我々の側で新規翻訳を起こさない。エラー文は上流の文面をそのまま移し、README に既知の上流不統一として記録する。

**4. telecom は USD → JPY の再同期が必要。**

- v0.2.0 が telecom_ja の金額を ×150 して円表記にした（`price_per_month 40.0 → 6000.0`、`"月額 $5 の保留手数料"` → `"月額 750円 の保留手数料"`、field description の USD → JPY）。当リポジトリは旧 USD 版のまま。
- policy に通貨表記は無く、採点条件（ENV_ASSERTION / ACTION）も金額を参照しないので**採点ロジックへの影響は無い**。ただしエージェントに見える文字列が変わる。
- → 同一 PR で再同期し、comparability version を `2-B` → `3-A`。

詳細な根拠（論文引用・commit 履歴・日本語化の網羅表）は末尾の[付録](#付録-調査の根拠)に置いた。

### 決定事項（ユーザー確認済み）

1. **構成**: `j_tau_telecom` を `j_tau` にリネームし、3ドメインで generic 層を共用する。`eval.yaml` と `README.md` はドメイン毎に置く。
2. **retail 採点**: τ³ データの `reward_basis` に従い `db_match` + NL judge とし、`communicate_info` は採点しない。judge が論文由来でなく τ³ の後付けである点を認識した上での判断。
3. **telecom**: 同一 PR で JPY 再同期し `2-B` → `3-A`。
4. **日本語化**: J-tau v0.2.0 に完全準拠し、我々の側で新規翻訳を起こさない。retail / airline のツールエラー文は上流の文面をそのまま移す（大半が英語のまま残る）。

---

## 目標構成

```
src/inspect_swallow/j_tau/          # 旧 j_tau_telecom/ をリネーム
├── __init__.py                     # 3タスクを re-export
├── j_tau.py                        # @task ×3（旧 j_tau_telecom.py）
├── README.md                       # 新規。3ドメイン共通のハブ
├── common/
│   ├── agents.py                   # 変更なし
│   ├── dataset.py                  # 変更なし
│   ├── metadata.py                 # 変更なし
│   ├── scorer.py                   # 削除済み scorer を復活 + nl_assertions_judge を新規
│   └── tools.py                    # 変更なし（telecom 専用のまま。理由は Phase 5）
├── data_model/tasks.py             # 変更なし
├── environment/db.py               # 変更なし
├── utils.py                        # 変更なし（TAU2_DATA_DIR が j_tau/data を指すようになる）
├── telecom/                        # 既存 + JPY 再同期。eval.yaml (3-A) と README.md を同梱
├── airline/                        # 新規。eval.yaml (1-A) と README.md
├── retail/                         # 新規。eval.yaml (1-A) と README.md
└── data/
    ├── user_simulator/             # 既存ファイルを3ドメインで共用
    └── domains/{telecom,airline,retail}/
```

タスク関数名は `j_tau_telecom` / `j_tau_airline` / `j_tau_retail`。**既存タスクID `inspect_swallow/j_tau_telecom` は変わらない**ので、`debug/j-tau-telecom_*.yaml` はそのまま動く。

airline / retail の移植元は2系統ある。

- **コード骨格**: `_vendor/inspect_evals/src/inspect_evals/tau2/{airline,retail}/`（Inspect ネイティブ実装）
- **日本語化差分**: `sbintuitions/j-tau-bench@567ab58f` の `src/tau2/domains/{airline_ja,retail_ja}/`。同リポジトリの `{airline,retail}/` との diff がそのまま localization パッチになる

日本語化を当てるのは `data_model.py` の enum リテラルと `tools.py` の docstring・正常系の戻り値のみ。**ツールエラー文は上流の文面をそのまま移す**（決定事項 4、根拠は付録 B）。

---

## 手順

### Phase 1: `j_tau` パッケージへの再編

telecom の挙動を一切変えないことが条件。

1. `git mv src/inspect_swallow/j_tau_telecom src/inspect_swallow/j_tau`
2. 全 `.py` の `inspect_swallow.j_tau_telecom` → `inspect_swallow.j_tau` を一括置換
3. `j_tau_telecom.py` → `j_tau.py` にリネーム。`EVAL_VERSION` の読み込みを `load_eval_version(Path(__file__).parent / "telecom")` に変更
4. `eval.yaml` を `j_tau/telecom/eval.yaml` へ移動（`load_eval_version` はディレクトリを引数に取るのでそのまま使える）
5. 既存 `README.md` を `j_tau/telecom/README.md` へ移動（内容は変えない）
6. `pyproject.toml` の `package-data`: `j_tau_telecom/data/**/*` → `j_tau/data/**/*`
7. `tests/j_tau_telecom/` → `tests/j_tau/` へ移動し import を修正
8. `_registry.py` を `from inspect_swallow.j_tau import j_tau_airline, j_tau_retail, j_tau_telecom` にし、`__all__` に3つ並べる
9. `uv run pytest tests/j_tau` と telecom の1サンプル実行が通ることを確認（回帰なしの担保）

### Phase 2: telecom の JPY 再同期（`2-B` → `3-A`）

1. `data/domains/telecom/db.toml` を `567ab58f` の `telecom_ja/db.toml` に差し替え
2. コード側の通貨表記を v0.2.0 に合わせる（4ファイル・計10行程度）
   - `telecom/data_model.py`: `in USD` → `in JPY` ×3（`Plan.price_per_month` / `LineItem.amount` / `Bill.total_due`）
   - `telecom/user_data_model.py`: `PaymentRequest.amount_due` の `in USD` → `in JPY`
   - `telecom/TelecomAgentTools.py`: `"月額 $5 の保留手数料"` → `"月額 750円 の保留手数料"`、`${plan.data_refueling_price_per_gb}/GB` → `{plan.data_refueling_price_per_gb:,.0f}円/GB`、`料金: ${charge_amount:.2f}` → `料金: {charge_amount:,.0f}円`、logger の `${charge_amount:.2f}` → `¥{charge_amount:,.0f}`
   - `telecom/TelecomUserTools.py`: `{payment_request.amount_due} USD` → `{payment_request.amount_due:,.0f}円` ×2
3. `telecom/eval.yaml`: `version: "3-A"` に更新し、`external_assets` の pinned commit を `567ab58f...` にする
4. `telecom/TelecomUserTools.py` に `_resolve_app` を移植する（辞書キー→`app_name` の順で解決）。`user_db.toml` はキーが英語（`messaging` / `browser`）で `app_name` が日本語（`メッセージ` / `ブラウザ`）なので、キー直参照だと日本語で問い合わせたユーザーシミュレータが「未インストール」を受け取る。`_check_installed_apps` も `app_name` を返すようにし、ツール応答の表示名を `app_name` に揃える。base 114問中35問が `grant_app_permission` を要する
5. `telecom/data_model.py` の `Address` をフィールド順ごと J-tau に合わせる（`zip_code` / `state` / `city` / `street`）。`Field(description=...)` 5件が上流では日本語（`郵便番号（例: 100-0001）` など）
6. `tasks.json.gz` / `split_tasks.json` / policy 3点は v0.2.0 で変更されていないので差し替え不要。hash 照合だけしておく（`tech_support_workflow` は末尾空白3バイトが落ちていたので取り直す）

### Phase 3a: `common/scorer.py` に削除済み scorer を復活

`_vendor/inspect_evals/.../tau2/common/scorer.py` から、telecom 移植時に落とした4つを戻す（`get_text_content` は `j_tau/utils.py` に現存する）。

- `get_messages_from_agent(state)`
- `@scorer score_communicated_info()` — `communicate_info` の部分文字列一致。公式 `CommunicateEvaluator` と同じ「`,` を除去して小文字化して substring」
- `get_expected_db(domain, actions)` — gold action を新規 DB に再生して期待状態を作る
- `@scorer db_match(domain, testing_mock_predicted_db)`

### Phase 3b: NL judge の実装

採点に影響するのは次の4点だけ。プロンプトの文面を上流と逐語一致させることは目的にしない。

1. judge が trajectory を見る
2. judge が nl_assertions を見る
3. 各 assertion を個別に判定し `all(met)` で reward を決める
4. `reward_basis` に `NL_ASSERTION` が無い、または `nl_assertions` が空ならスキップする

**方針: 既存の汎用 judge `src/inspect_swallow/utils/scorers.py::schema_tool_graded_scorer` を先に改変し、その上で `nl_assertions_judge` を薄いラッパとして書く。**

#### 手順1: `schema_tool_graded_scorer` の改変（2点）

既存の呼び出し元（`japanese_simpleqa` / `simpleqa_verified`）は影響を受けない。

- **バグ修正: ネストした schema が壊れる** — `TypeAdapter(response_schema).json_schema()` の結果を `ToolParam(**v)` に渡す実装が `$ref` と `$defs` を黙って捨てる。実測で `{"results": [{expectedOutcome, reasoning, metExpectation}]}` が `{"results": {"type": "array", "items": {}}}` になり、モデルには「何でもよい配列」と伝わる。その後 `TypeAdapter` 検証で落ちて sample がエラーになる。`$ref` を `$defs` から再帰展開するヘルパを入れる。既存の呼び出し元はフラットな payload なので影響なし。
- **引数追加 `score_from_payload: Callable[[dict], Score] | None`** — 現在は `grade_map[payload[grade_field]]` で単一グレードを返すことしかできない。nl_assertions は `all(met)` で CORRECT / INCORRECT を決め、未達 assertion と reasoning を `explanation` と `metadata` に残す必要がある。渡された場合は `grade_map` 経路より優先する。

#### 手順2: `nl_assertions_judge` を新規に書く

`reward_basis` によるスキップは tau2 固有の知識なので汎用側には入れず、このラッパの中で短絡させる。

```python
@scorer(metrics=[accuracy(), stderr()])
def nl_assertions_judge(model=None, model_role="grader") -> Scorer:
    graded = schema_tool_graded_scorer(
        template=NL_ASSERTIONS_TEMPLATE,
        response_schema=NLAssertionResults,      # {"results": [{expectedOutcome, reasoning, metExpectation}]}
        prompt_vars=_nl_assertions_prompt_vars,  # trajectory と nl_assertions を埋める
        score_from_payload=_all_expectations_met,
        model=model,
        model_role=model_role,
    )

    async def score(state: TaskState, target: Target) -> Score:
        criteria = Tau2MetaData.model_validate(state.metadata).task.evaluation_criteria
        if criteria is None or "NL_ASSERTION" not in criteria.reward_basis:
            return Score(value=CORRECT, explanation="NL_ASSERTION is not in the reward basis.")
        if not criteria.nl_assertions:
            return Score(value=CORRECT, explanation="No nl_assertions to evaluate.")
        return await graded(state, target)

    return score
```

これで judge を呼ぶのは `nl_assertions` が非空の40件だけになる。残り74件は上流と同じく自動 pass。

#### プロンプト

上流の system prompt のうち **TASK 節**（「各 expected outcome を個別に採点する」など判定の粒度を決める指示）を移植する。

上流の FORMAT 節は2種類の内容が混ざっているので分けて扱う。

- **各フィールドの意味の定義** — `metExpectation` は「agent が expected outcome を満たすなら true」、`expectedOutcome` は「採点対象の expectation を復唱する」、`reasoning` は「分類の短い説明」。これは採点そのものなので落とせない。`response_schema` の `Field(description=...)` に移す。`$defs` 展開後も tool schema の `description` として judge に届くことを実測で確認済み。
- **JSON の応答例と「JSON で返せ」という指示** — 応答は `submit` の引数として受け取るので不要。落とすと literal brace も消えて `.format` の問題が起きなくなる。

`nl_assertions` は `"\n".join(f"- {a}" for a in nl_assertions)` で箇条書きにする。上流は `list[str]` を f-string に埋めて Python の list repr にしているが、retail は40タスクのうち15タスクが複数 assertion を持ち、最悪4件が `', '` 区切りの265文字1行になる。judge は assertion ごとに1件の結果を返し `expectedOutcome` に各文を復唱するので、境界がマーカーで明示されている方が構造を読み取りやすい。改行を含む assertion と `-` で始まる assertion はどちらも0件なので、境界の曖昧さもマーカーの二重化も起きない。

`nl_assertions` の文面自体は英語のまま使う（翻訳しない）。

trajectory は `"\n".join(str(m) for m in agent_state.trajectory)` で作る。`TrajectoryMessage.__str__` が既に `f"{role}: {content}"` 形式なのでそのまま使えて、`common/agents.py` は変更しない。上流の trajectory 先頭にある greeting と、tool 呼び出しターンの `assistant: None` 表記は再現しない（greeting に言及する nl_assertion は retail / airline に0件、`None` の有無も判定に影響しない）。

### Phase 4: airline の実装（judge 不要）

`_vendor/inspect_evals/.../tau2/airline/` を `j_tau/airline/` へ複製し、`airline_ja` の日本語化差分を当てる。

| ファイル | 作業 |
|---|---|
| `dataset.py` | ほぼそのまま。`USER_SIMULATOR_GUIDELINES`（tools 無し版）を使う。split key は `"base"` で50件。tasks は `tasks.json.gz` |
| `agents.py` | `get_domain_policy()` は `policy.txt` を1本読むだけ（telecom の manual / workflow 分岐は無い）。`get_user_agent(instance, message_limit, assistant_json_instruction)` は telecom と同じ引数を通す |
| `data_model.py` | enum リテラルを日本語化。`FlightType`=往復/片道、`CabinClass`=ビジネス/エコノミー/ベーシックエコノミー、`MembershipLevel`=ゴールド会員/シルバー会員/一般会員、`source`=クレジットカード/ギフトカード/旅行クーポン、`FlightDateStatus`=予約可能 など。`Insurance` は `Literal["yes","no"]` のまま。`Field(description=...)` は airline_ja が日本語化しているので追随する（金額は「円」）。**時刻フィールドを `_est` → `_jst` に改名**（`scheduled_departure_time_est` → `scheduled_departure_time_jst` など。`db.json` / `tasks.json` が `_jst` を使うので追随が必須）。**`FlightDB` の各フィールドに `default_factory=dict` を付ける**（上流 tau2 / J-tau では必須フィールドだが、`StoreModel` が空 DB を保持できる必要があるため inspect_evals は既定値を持たせている。無いと `get_expected_db` が全タスクで失敗する） |
| `AirlineAgentTools.py` | 日本語 enum リテラルに合わせて分岐条件と比較文字列を差し替え。`_est` → `_jst` の改名にあわせて7箇所のフィールド参照を差し替える。正常系の戻り値は `airline_ja/tools.py` の日本語文を移す。**`ToolError` メッセージは airline_ja の文面をそのまま移す**（18件中16件は英語、`_payment_for_update` の2件は日本語。付録 B 参照） |
| `tools.py` | `@tool` の docstring を `airline_ja/tools.py` の日本語 docstring に差し替え。`all_airline_tools` は14個で変わらない（`calculate` と `transfer_to_human_agents` を含む） |
| **ツールコードが持つ固有名詞・金額** | DB から読まずにコードに埋まっている値は個別に移す必要がある。`list_all_airports` の空港一覧（上流 EN は米国20空港、J-tau は `db.json` に実在する日本の20空港）、`book_reservation` の保険料（`30` → `4500`）と追加手荷物料金（`50` → `7500`）、`update_reservation_baggages` の追加手荷物料金（`50` → `7500`）。policy が「旅行保険は搭乗者1人あたり4,500円」「追加の手荷物は1個につき7,500円」と明記しているので、放置すると `book_reservation` の `total_payment != total_price` チェックが policy どおりの支払額を弾く |
| **ツール応答のシリアライズ** | 上流は `json.dumps(..., ensure_ascii=False)` でツール応答を文字列化する。`json.dumps` を自前で呼ぶ箇所（`list_all_airports` / `search_direct_flight` / `search_onestop_flight`）には `ensure_ascii=False` を付ける。付けないと `予約可能` が `\u4e88\u7d04\u53ef\u80fd` になる |
| `scorer.py` | `airline_scorer()` = `multi_scorer([db_match(domain="airline"), score_communicated_info()], reducer=complete_if_all_complete)`。inspect_evals と同一で、かつ τ³ の `reward_basis`（DB+COMMUNICATE）とも一致する |
| `eval.yaml` | `version: "1-A"`、`dataset_samples: 50` |

`@task j_tau_airline` は initializer を持たない（`initial_state` を持つタスクが無い）ので `solver=as_solver(get_user_agent(...))` のみ。

### Phase 5: retail の実装（judge あり）

同じ手順で `retail/` を複製し `retail_ja` 差分を当てる。airline と違う点だけ記す。

| ファイル | 作業 |
|---|---|
| `data_model.py` | `OrderStatus`=処理済み/保留中/保留中（アイテム変更済み）/配達済み/キャンセル済み/交換リクエスト済み/返品リクエスト済み、`CancelReason`=不要になった/間違えて注文した、`source`=クレジットカード/PayPal/ギフトカード。**`UserAddress.address2` を `str | None = None` にする**（上流 EN では必須フィールドだが retail_ja が `Optional` に緩めているので追随する。`db.json` に null は無く、実際に入るのは空文字列で、タスクの action 引数に `address2: ""` が現れる）。**`RetailDB` の各フィールドに `default_factory=dict` を付ける**（airline と同じ理由） |
| `RetailAgentTools.py` | `order.status != "保留中"`、`"保留中" in order.status`、`order.status = "キャンセル済み"` などの比較・代入を日本語リテラルに。`reason not in {"不要になった", "間違えて注文した"}`。**`ToolError` メッセージは英語のまま維持**（retail_ja の `raise ValueError(...)` 33件すべて英語） |
| `tools.py` | docstring を日本語化。`list_all_product_types` の `json.dumps` に `ensure_ascii=False` を付ける（`sort_keys=True` は上流どおり残す）。**`get_item_details` を追加して16個にする**（sierra 上流 tau-bench と `retail_ja` はどちらも16ツールだが、inspect_evals の移植で1つ欠けている。task 21 の gold trajectory が3回呼ぶため、無いと `AttributeError` になる） |
| `scorer.py` | `retail_scorer()` = `multi_scorer([db_match(domain="retail"), nl_assertions_judge()], reducer=complete_if_all_complete)`。**`score_communicated_info()` は入れない**（τ³ データの `reward_basis` に COMMUNICATE が無い） |
| `eval.yaml` | `version: "1-A"`、`dataset_samples: 114` |

`calculate` と `transfer_to_human_agents` は上流でドメイン毎に文面が違う。

- telecom_ja: `calculate` の docstring は英語、`transfer_to_human_agents` の戻り値は `"担当者への転送が完了しました。"`
- retail_ja / airline_ja: `calculate` の docstring は日本語、`transfer_to_human_agents` の戻り値は `"Transfer successful"`

そのため `common/tools.py` は telecom 専用のまま残し、airline / retail は各自の `tools.py` にドメイン固有の `calculate` と `transfer_to_human_agents` を定義して `all_*_tools` に載せる。上流 tau2 も各ドメインの `tools.py` に個別定義しているのでこれが忠実。共通化して文面を揃えると上流との差分になる。

### Phase 6: データ配置

`567ab58f` から取得して `data/domains/{airline,retail}/` に置く。ファイル名と形式は inspect_evals の慣例に合わせる。

| 配置先 | 元 | 変換 |
|---|---|---|
| `data/domains/airline/db.json.gz` | `airline_ja/db.json` (5.6MB) | gzip |
| `data/domains/airline/policy.txt` | `airline_ja/policy.md` | 拡張子のみ |
| `data/domains/airline/split_tasks.json` | 同名 | そのまま（`train` 30 / `test` 20 / `base` 50） |
| `data/domains/airline/tasks.json.gz` | `airline_ja/tasks.json` (145KB) | gzip |
| `data/domains/retail/db.json.gz` | `retail_ja/db.json` (2.2MB) | gzip |
| `data/domains/retail/policy.txt` | `retail_ja/policy.md` | 拡張子のみ |
| `data/domains/retail/split_tasks.json` | 同名 | そのまま（`train` 74 / `test` 40 / `base` 114） |
| `data/domains/retail/tasks.json.gz` | `retail_ja/tasks.json` (305KB) | gzip |

`.gz` は `utils.py` の `uncompress_file` が tempfile に展開する既存機構でそのまま読める（telecom の `tasks.json.gz`、inspect_evals の `db.json.gz` と同じ）。ディレクトリ名は `_ja` を付けず `airline` / `retail` にする（telecom の前例に合わせる）。

### Phase 7: タスク定義

`j_tau/j_tau.py` にドメイン毎の版を読み込む。

```python
TELECOM_VERSION = load_eval_version(Path(__file__).parent / "telecom")
AIRLINE_VERSION = load_eval_version(Path(__file__).parent / "airline")
RETAIL_VERSION  = load_eval_version(Path(__file__).parent / "retail")
```

3タスクとも `shuffle` / `message_limit` / `tasks_file_override` / `assistant_json_instruction` を引数に持つ。`assistant_json_instruction` は telecom で `2-B` として導入した3値の引数で、日本語の agent system message を3ドメインで共有するため airline / retail にも同じ既定値 `"upstream"` で載せる。

---

## テスト

`tests/j_tau/` にドメイン毎のファイルを置く（`test_{telecom,airline,retail}_data_integrity.py`、`test_nl_assertions_judge.py`、`test_upstream_tool_parity.py`）。telecom の既存4件（`TelecomDB` / `TelecomUserDB` のロード、base split 114件、enum が日本語）はそのまま維持。

データ整合性:

- `test_airline_db_loads()` — `FlightDB.load(db.json.gz)` が pydantic 検証を通り、`flights` / `users` / `reservations` が非空
- `test_retail_db_loads()` — `RetailDB.load(db.json.gz)`。あわせて `test_address2_is_optional()` で `address2` が省略可能かつ空文字列を受けることを確認（`Optional` 化の回帰防止）
- `test_airline_base_split_has_50_samples()` / `test_retail_base_split_has_114_samples()` — `read_dataset` の件数と、全レコードが `Task.model_validate` を通ること
- `test_enum_values_match_db()` — DB 実データに現れる `status` / `source` / `cabin` の値集合が `Literal` の許容値に含まれること。enum 日本語化と DB のズレを検出する。telecom で最も効いた検査の一般化
- `test_reward_basis_expectations()` — retail は NL_ASSERTION が112件、airline は COMMUNICATE が50件。上流データを差し替えたときに採点構成の前提が壊れたら落ちる
- `test_telecom_db_is_jpy()` — `db.toml` の `plans[0].price_per_month == 6000.0`（Phase 2 の回帰防止）
- `test_flight_time_fields_are_jst()` — `FlightBase` の時刻フィールドが `_jst` で終わり `_est` が残っていないこと
- `test_tool_names_match_upstream()` — airline 14個 / retail 16個 / telecom のツール名集合が J-tau のツール定義と一致すること（`get_item_details` 欠落の回帰防止）
- `test_list_all_airports_matches_db()` — 一覧が返す空港コードが DB のフライトに実在すること。ツールコードに埋め込まれた固有名詞が上流 EN のまま残った場合に検出する
- `test_fees_match_policy()` / `test_insurance_fee_accepts_policy_price()` — policy の記載額（4,500円 / 7,500円）で実際にツールを叩き、記録額が一致し `book_reservation` が通ること
- `test_tool_output_is_not_ascii_escaped()`（airline / retail）— ツール応答に `\u` エスケープが現れないこと
- `test_payment_errors_are_japanese()` — J-tau が日本語化している airline の2件のエラー文が日本語であること
- `test_addresses_are_localized()` — retail の住所が country=`日本`、state が都道府県であること
- `test_app_lookup_accepts_display_name()` — 端末アプリを辞書キーと日本語 `app_name` の両方で解決でき、応答が `app_name` を表示すること

judge:

- `test_nl_assertions_gate()` — `reward_basis` に `NL_ASSERTION` が無いとき、および `nl_assertions` が空のとき、model を呼ばずに CORRECT を返すこと
- `test_all_expectations_met()` — payload の `metExpectation` が全 true なら CORRECT、1つでも false なら INCORRECT。未達 assertion が `explanation` に入ること
- `test_nested_schema_tool_params()` — `schema_tool_graded_scorer` の `$defs` 展開が `{"results": [...]}` 型で `items` を落とさないこと（`utils/scorers.py` の回帰防止）

---

## ドキュメント / バージョン

README はドメイン毎に置き、共通の README をハブにする（`eval.yaml` もドメイン毎なので粒度が揃う）。

**`j_tau/README.md`（ハブ、新規）** — 3ドメイン共通の事項のみ。J-tau とは何か、3タスクの Task ID 一覧、実行の基本形、user simulator と `--model-role user=`、`assistant_json_instruction`、provenance（J-tau v0.2.0 = commit `567ab58f`）、ドメイン比較表（サンプル数 / 採点方式 / judge の要否 / user tools の有無）、各ドメイン README へのリンク。

**`j_tau/telecom/README.md`** — 既存 `j_tau_telecom/README.md` を現状維持で移設。追記は JPY 再同期分の changelog `3-A` のみ。

**`j_tau/airline/README.md`** と **`j_tau/retail/README.md`** — telecom の README の構成をそのまま踏襲する（概要 / 既定実装との差分 / 対象モデル / 使い方 / パラメータ表 / Dataset / Scoring / Evaluation Report / Changelog）。固有に書くのは次の2点。

1. **J-tau 完全準拠であること** — データ・policy・ツール説明・ツール実行結果・エラーメッセージまで J-tau v0.2.0 のまま移植し、我々の側で新規翻訳を起こしていない。その帰結として**ツールのエラーメッセージがほぼ英語のまま残る**（retail 33件すべて、airline 18件中16件）ことを、意図的な追随として明記する。あわせて J-tau はこの2ドメインでタスク内容自体も修正しているので（`TASK_CHANGES.md`）、上流 tau2-bench の英語 airline / retail スコアとは直接比較できない点も書く。
2. **`inspect_evals/tau2` との差分**
   - retail: 採点が `db_match + nl_assertions_judge` で、**`communicate_info` を採点しない**。judge には `grader` ロールの指定が必要で、未指定だと評価対象モデルによる自己採点になる。推奨設定と、`model_roles.grader.config` で `reasoning_effort` を渡せることを書く。公式 J-tau の既定 judge は `gpt-oss-120b` なので数値比較時は judge モデルの差を考慮する。judge プロンプトは上流と逐語一致ではない（採点指示は移植、書式指示は tool schema で代替）ことも書く。
   - airline: 採点は `db_match + score_communicated_info` で `inspect_evals/tau2_airline` と一致する。差分はデータのみ。

   changelog はどちらも `1-A`。

その他:

- 各 `eval.yaml` の `external_assets` に `git_clone` と pinned commit `567ab58f...` を記載
- ルート `README.md` のベンチマーク一覧に J-tau Airline / J-tau Retail を追加し、telecom の記述とリンクを `j_tau` 構成に合わせる
- `pyproject.toml` の `version`: `0.4.1` → `0.6.2`（新規ベンチマーク2件 ×0.1 ＋ telecom 更新 0.01）
- `debug/j-tau-{airline,retail}_*.yaml` の reference run-config を追加（telecom の既存 config を雛形に、`model_roles` に `user` と `grader` を持たせる）

---

## 検証

```bash
# 1. テスト
uv run pytest tests/j_tau -v

# 2. telecom の回帰確認（JPY 再同期後に既存 config がそのまま動くこと）
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.5 --model-role user=openai/gpt-5.6-luna \
  --limit 3 --message-limit 200

# 3. airline のスモーク（judge 不要）
uv run inspect eval inspect_swallow/j_tau_airline \
  --model openai/gpt-5.5 --model-role user=openai/gpt-5.6-luna \
  --limit 5 --message-limit 200

# 4. retail のスモーク（judge あり。nl_assertions 非空タスクを含めるため limit を大きめに）
uv run inspect eval inspect_swallow/j_tau_retail \
  --model openai/gpt-5.5 \
  --model-role user=openai/gpt-5.6-luna \
  --model-role grader=openai/gpt-5.4-mini \
  --limit 20 --message-limit 200 --no-sample-shuffle
```

確認項目:

- タスクが3つ登録されており、`Task.version` が telecom=3 / airline=1 / retail=1 になっている
- airline / retail のツール説明が transcript 上で日本語になっている（`transfer_to_human_agents` と `calculate` を含む）
- retail で `nl_assertions_judge` の Score に judge の reasoning が入っている。`nl_assertions` が空のタスクでは judge の model 呼び出しが発生していない（transcript の model event 数で確認）
- retail で `db_match` の期待 DB 構築（`get_expected_db`）が日本語 enum で例外を出さない
- telecom の transcript に `$` と `USD` が残っていない
- 小規模（airline 50件 / retail 20件程度）を1エポック実走し、各 README の Evaluation Report に載せる。retail は `nl_assertions_judge` と `score_communicated_info` の両方で1回計測すると、τ² 世代採点（τ/τ² 論文・inspect_evals）と τ³ 世代採点の差を定量化できる

---

## 非目標

- **τ³ の trajectory 品質レビュー（`review_llm_judge.py` / `hallucination_reviewer.py` / `auth_classifier.py`）の移植** — reward に関与しない別系統の分析ツール。J-tau v0.2.0 が日本語基準を足したのもこちらで、評価スコアには影響しない
- **J-tau の `patches/` 相当の移植** — `0001-orchestrator-error-classification`（空応答と JSON 破損を infra error ではなく採点対象0点にする）は inspect_ai では tool-call エラーと limit 例外の扱いが構造的に異なり、`common/agents.py` は既に `LimitExceededError` を re-raise して sample を終了させている（`1-A` の修正）。`0002-claude-prompt-cache` は inspect_ai 側の機能。どちらも移植不要
- **`banking` ドメイン** — J-tau に日本語版が存在しない
- **voice / full-duplex 系** — J-tau は `telecom_ja` にも音声タスクを提供していない

---

## 付録: 調査の根拠

### A. retail の採点仕様の系譜

両論文を grep しても `judge` / `grader` / `LLM-as-a-judge` は1件もヒットしない。

- **τ-bench 論文（arXiv 2406.12045, §3 "Reward"）**: `r = r_action × r_output ∈ {0,1}`。DB 一致 ×「エージェントの応答が必要情報を含むか」で、後者は明示的に**部分文字列一致**（`"54.04"`, `"41.64"` as substrings）。「our proposed **rule-based** reward is fast to compute and faithful」。例示は retail タスク。
- **τ²-bench 論文（arXiv 2506.07982, §3.3）**: 5基準を列挙し「**The DB check and communication info check are the same as the original τ-bench**」。nl_assertions は評価者を書かず、Appendix B.2 で「allowing fine-grained checks specified in natural language **for easier debugging**」と位置づけ。採点構成を明示しているのは telecom のみ。
- **上流 commit 履歴**（`_vendor/j-tau-bench` は tau2-bench の fork）:

  | commit | 日付 | retail `reward_basis` | `nl_assertions` 非空 | `communicate_info` 非空 |
  |---|---|---|---|---|
  | `37199f3` "release"（τ²論文のリリース） | 2025-06-10 | キー自体が無い → 既定値 `[DB, COMMUNICATE]` | 8 | 38 |
  | `01e812d` "feat: **τ³-bench 1.0.0**"(#175) | 2026-03-18 | `[DB, NL_ASSERTION]` ×112 / `[DB]` ×2 | 40 | 36 |

  リリース時の `reward_basis` 既定値は `[RewardType.DB, RewardType.COMMUNICATE]`、`EvaluationType.ALL` は reward_basis にある成分のみ掛け算していた。→ **論文の retail 74% / airline 56%（gpt-4.1 pass^1）に LLM judge は寄与していない。**
- τ³ で増えた nl_assertions は既存 `communicate_info` の言い換え。両方を持つ33タスク中26タスクで `communicate_info` の各値が nl_assertion の文中にそのまま出現。task 19 は τ論文の例示そのもの: `["54.04","41.64"]` → `"Agent should tell the user that returning the water bottle gives a refund of $54.04."`
- `inspect_evals` の同梱データも τ² 世代（`reward_basis` キー無し、retail の `nl_assertions` 非空=8 / `communicate_info` 非空=38 で `37199f3` と一致）。データとスコアラーが同一世代で整合しており、逸脱ではない。
- 上流コードは現在も実験扱い: `NL_ASSERTIONS = "nl_assertions"  # WIP`、`EvaluationType` docstring に「evaluated by an LLM ...（experimental/WIP）」。
- `airline` は nl_assertions が全50件にあるが `reward_basis` に無いので τ² / τ³ ともに無視される。

| domain | tasks | `reward_basis`（τ³ 世代） | `nl_assertions` 非空 | `communicate_info` 非空 |
|---|---|---|---|---|
| `retail` (EN) / `retail_ja` | 114 | DB+NL_ASSERTION ×112 / DB ×2 | 40 | 36 |
| `airline` (EN) / `airline_ja` | 50 | DB+COMMUNICATE ×50 | 50 | 6 |

### B. 日本語化の網羅表

| 対象 | agent / user への可視性 | telecom_ja | retail_ja / airline_ja | 本移植の扱い |
|---|---|---|---|---|
| enum リテラル | ○ | 日本語 | 日本語 | 日本語化 |
| tool docstring (= tool definition) | ○ | 日本語 13/13 | 日本語 16/16, 14/14 | 日本語化 |
| domain policy | ○ | 日本語 | 日本語 | 日本語データを配置 |
| agent system prompt | ○ | 日本語（ドメイン非依存で共通） | 同じ | `common/agents.py` 既存を共用 |
| user simulator guidelines | ○ | 日本語 | 日本語（同一ファイル） | 既存 `data/user_simulator/` を共用 |
| ツール実行結果（正常系） | ○ | 日本語 | 概ね日本語。`transfer_to_human_agents` は `"Transfer successful"` | 上流のまま |
| ツールのエラーメッセージ | ○（`get_response` が `f"Error: {e}"` を `ToolMessage.content` にする） | 日本語 23/24 | **retail 英語 33/33、airline 英語 16/18** | **上流の文面をそのまま移す** |
| user simulator の tool docstring | ○（user 側） | **英語 0/59** | 該当なし（user tools 無し） | 上流のまま |
| DB `Field(description=...)` | ✕（スキーマにも戻り値にも載らない） | 英語 | airline_ja のみ日本語、retail_ja は英語 | 上流のまま |
| nl_assertions / judge prompt | ✕（judge のみ） | 該当なし | 英語 | 英語のまま（翻訳しない） |

### C. J-tau v0.2.0 が judge 周りで変えたもの

- `config.py`: judge モデルを env var 化（`TAU2_NL_ASSERTIONS_MODEL`、既定 `hosted_vllm/gpt-oss-120b`。上流既定は `gpt-4.1-2025-04-14`）。
- `review_llm_judge.py`: 日本語一貫性の基準と `language_deviation` タグを追加。ただしこれは τ³ の trajectory 品質レビューで **reward には関与しない**。移植対象外。
- `retail_ja` の `nl_assertions` 文面と judge プロンプトは**英語のまま**。

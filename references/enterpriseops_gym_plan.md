# EnterpriseOps-Gym 1.1 実装計画

初版: 2026-12-03

## 関連資料

紹介記事：https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1
公式実装：https://hub.harborframework.com/orgs/servicenow-ai-org/datasets/enterpriseops-gym-v1-1
v1.0の実装：https://github.com/ServiceNow/EnterpriseOps-Gym
v1.0に基づく論文：https://openreview.net/forum?id=QKy6cKEiEB

## 概要

- EnterpriseOps-Gym [Malay+, ICML 2026] (以下，本ベンチマーク) の v1.1．業務アプリ（顧客サポート，人事，IT サービス管理）の DB を MCP ツールで操作し，最終状態を SQL で採点する．LLM judge は使わない．
- 実装するのは v1.1．公式実装は Harbor  [servicenow-ai-org/enterpriseops-gym-v1-1@1.0.0](https://hub.harborframework.com/orgs/servicenow-ai-org/datasets/enterpriseops-gym-v1-1) にある．
- v1.0 の system_prompt・user_prompt・verifier がすべて書き直され，解けない設問が修正されている

## アーキテクチャ

本ベンチマークの特徴は，業務アプリが Stateful な MCP サーバとして提供されることである．

公式実装（Harbor）は エージェント，MCP サーバ，seed SQL の投入，ゲートウェイ の4つのコンテナを1つの compose で起動する．我々の実装では MCP サーバだけをサンドボックスで起動して，DBを初期化してから使い始める．エージェントは Inspect のプロセス内，つまりホスト側で動かす．ゲートウェイの役割は，ホスト側の実装およびサンドボックス側の中継スクリプトが分担する．

* MCP サーバをサンプルごとに専用のサンドボックスで起動する．
* ホストとサンドボックスの通信は `exec` を使う．
* ビルド済みイメージではなく Dockerfile をビルドする．公式のイメージを digest で固定して `FROM` し，`USER root` と `HEALTHCHECK NONE` を追加する．Docker，Daytona，E2B，Modal で同じ Dockerfile を使ってよい（E2B と Modal は未検証）．
* サンドボックスが起動したら，中継スクリプトおよび seed SQL をサンドボックスに送り込む．
* ホストから中継スクリプトを `start` → `seed` → `list` の順に呼ぶ．
* ツール定義は公式実装にならって静的に渡す．solver の初期化（`list`）でツール定義を取得して，組み込みクラス `ToolDef` に変換してからハーネスにセットする．ツール定義のスキーマは公式実装と一致させる．
* 採点方法は公式実装 (verify.py) を完全に踏襲する．
* 設問ごとに1つ以上のverifierが存在するので，設問単位の正解率 `accuracy`（全 verifier 通過）を主指標，設問ごとの verifier 通過率のマクロ平均 `verifier_accuracy` を副指標にする

### 中継スクリプト

サンドボックス内で MCP サーバとホストを仲介する Python スクリプト（`eops_client.py`）．

* 公式のイメージで動くように，Python 3.11 の標準ライブラリだけで実装する
* 入出力: 標準入力で要求の JSON を1つ受け取り，標準出力に結果の JSON を1つ返す．結果は MCP サーバの応答が得られたら `{"ok": true, ...}`（応答がエラーでも `true`），応答が得られなければ `{"ok": false, "error_type": <urllib の例外のクラス名>, "error": ...}`．`URLError` は `reason` のクラス名にする
* ヘッダ（`x-database-id` とコンテキスト用ヘッダ）は，ホストが要求に入れて渡したものをそのまま付ける
* JSON-RPC の応答の null を除去して返す

処理の種類（`op`）は以下の通り．

| `op` | 使う場面 | 内容 |
|---|---|---|
| `start` | 初期化 | `/health` が応答しなければ uvicorn を別プロセスで起動し，応答するまで待つ |
| `seed` | 初期化 | 渡されたパスの SQL で DB を作る（`POST /api/seed-database`） |
| `list` | 初期化 | ツール定義を取得する（`POST /mcp` の `tools/list`） |
| `call` | 回答 | ツールを実行する（`POST /mcp` の `tools/call`） |
| `sql` | 採点 | verifier の SQL を実行する（`POST /api/sql-runner`） |

### ツール呼び出しの流れ

1. モデルがツール名（`name`）と引数（`arguments`）を指定してツールを呼ぶ
2. ホストが，処理の種類（`op`）とヘッダ（`headers`）を足した JSON 文字列を作り，`exec` でサンドボックスの中継スクリプトに渡す
3. サンドボックスに置いた中継スクリプトが `op` に応じて `localhost:8005` に POST し，応答を標準出力経由でホストに返す
4. ホストが MCP の `content` をモデルに返す．`isError` や JSON-RPC のエラーは `ToolError` にする

### ゲートウェイの処理の扱い

公式実装に存在するゲートウェイは以下のように処理を分担する．

| ゲートウェイの処理 | 扱い |
|---|---|
| ヘッダの付与 | 中継スクリプトが行う．値はホストが渡す |
| ツールの絞り込み | v1.1 では不要なので実装しない |
| ツール定義の null の除去 | 中継スクリプトが行う．JSON-RPC の応答全体から除去する |
| MCP クライアント向けの互換処理 | MCP クライアントを使わないので，不要 |

## 公式実装のタスク構造

Harborを用いている公式実装のタスク構造は以下の通り．

| 項目 | 内容 |
|---|---|
| 1問の構成 | `instruction.md`，`task.toml`，`environment/`（compose，seed SQL，gateway.py など），`tests/`（verify.py，`enterpriseops.json`） |
| `enterpriseops.json` | system_prompt，user_prompt，selected_tools，restricted_tools，gym_servers_config（MCP サーバ名，seed SQL のパス，コンテキスト用ヘッダ），verifiers |
| MCP サーバのイメージ | `ghcr.io/servicenow/eops11-mcp-{csm,hr,itsm}`．ドメインごとに1つ．実装は Python 3.11 + FastAPI + uvicorn，ポート 8005 |
| マルチテナント | `/api/seed-database` に `database_id` と SQL を送ると DB ができ，以後は `x-database-id` ヘッダで切り替わる |
| seed SQL | 設問ごとに1ファイル．種類は CSM 16，HR 4，ITSM 11 |
| ツール数 | CSM 89 / HR 89 / ITSM 93．1問ごとにドメインのツールを全部渡す．ツールを制限する `restricted_tools` は全問指定なし |
| コンテキスト用ヘッダ | `gym_servers_config[].context` のキー（`x-hr-user-token`，`email`，`user_id` など）．先頭の `x-` を外し，`_` を `-` にして小文字化し，`x-` を付け直して送る |
| verifier |  |
| ポリシー（system_prompt） | 規則および，依頼の一部を控える要求などが書いてある．中央値 1,166語 |

## 実装計画

ブランチは `feature/enterpriseops-gym`. ただし inspect_harbor を使うので PR #11 がマージ済みならば main から差分を持ってきてから作業するとよい．

### ベンチマーク本体 `src/inspect_swallow/enterpriseops_gym/`

| ファイル | 内容 |
|---|---|
| `task.py` | `enterpriseops_gym_v1_1` タスク．引数は `domains`（`csm` / `hr` / `itsm`，既定は全部）と `compose_extensions` だけ．Harbor の ref は `1.0.0` に固定する．サンドボックスの種類は Inspect の `--sandbox` で指定する（既定は `docker`） |
| `dataset.py` | hub から取得し，指定のドメインの設問を Sample にする．Sample の id は Harbor のタスク名（例：`eops11-public-enterpriseops-104_hr__task_…`）．296問で一意で，実行ごとに変わらない．サンドボックスはサービス1つの compose（`build:` に `docker/<domain>`） |
| `docker/<domain>/Dockerfile` | 公式のイメージを digest で固定して `FROM` し，`USER root` と `HEALTHCHECK NONE` を足す |
| `environment.py` | 中継スクリプトの配置，初期化（`start` → `seed` → `list`）の呼び出し，ツールの動的生成 |
| `eops_client.py` | 中継スクリプト．`start` / `seed` / `list` / `call` / `sql` |
| `solver.py` | まず初期化をして，動的に作ったツール定義を渡して `react()` を回す |
| `scorer.py` | verify.py と同じ値の取り出しと比較 |
| `eval.yaml` | `tasks.name` は `enterpriseops_gym_v1_1`．バージョン 1-A，296問，`requires_internet: false`，sandbox は solver と scorer |
| `README.md` | 公式実装との差分，動作検証．リポジトリの developer guide に倣う．`accuracy` は紹介記事の pass@1 にあたると書く |
| `_registry.py` | `enterpriseops_gym_v1_1` を登録 |
| `pyproject.toml` | package-data に `enterpriseops_gym/docker/*/Dockerfile` を追加．バージョンを +0.1 |

### サンドボックス

- サービス1つの compose．`image` はローカルのタグ名，`build` は `docker/<domain>`．provider にビルドさせる
  - タグには Dockerfile の内容のハッシュを入れる．同じタグのイメージがあると作り直されないため
  - Daytona では非対応なので，公式イメージは使わない．compose の `user: root` では代替できなかった
  - Daytona では非対応なので，build args は使わない．Dockerfile はドメインごとに分ける
- MCP サーバの起動は中継スクリプトの `start` コマンドを使う．Dockerの CMD には頼らない
- `database_id` はサンプルごとに `inspect_<uuid>` を作る．`TaskState.store` に入れて scorer に渡す
- リソースは 1 vCPU / 1 GB / 3 GiB（Daytona の既定値と同じ）．compose に書く
  - サービスに `cpus: 1` と `mem_limit: 1024m`，`x-daytona.resources` に `cpu: 1`，`memory: 1`，`disk: 3`
  - `x-daytona.resources` は `cpus` / `mem_limit` から作られる値を丸ごと置き換えるので，3つとも書く
  - Daytona のリソースは `compose_extensions` の `x-daytona.resources` で上書きできる

### ツール

ツール定義（初期化の `tools/list` の結果から作る）

- `tools/list` の全ツールを，ツール定義 `ToolDef` にする．ツールの取捨選択は不要
  - `name` と `description` はそのまま使う
  - 引数の定義（`ToolParams`）は `inputSchema` から作る．`ToolParams` に無いキーは捨てる
  - `max_output=0` にして，ツールの結果を切り詰めない．既定値の16KB にすると一覧系のツールの結果がtrimされてしまうため
  - `parallel` は既定（`False`）のままにする．モデルが複数のツールをまとめて呼び出した場合は，モデルが指定した順に実行する
- `selected_tools` が `tools/list` の全ツールと一致しなければ，初期化のエラーにする
- エージェントに渡すのは MCP のツールだけ．bash は渡さない

ツール呼び出し（`ToolDef` の実行関数）

- 実行関数は `async def execute(**kwargs: Any)` にする．名前が `kwargs` で型が `Any` のときだけ，Inspect はモデルの引数をそのまま渡す（他の名前だと全呼び出しが引数不足のエラーになる）
- モデルの引数はそのまま送る．`null` も捨てない
- 実行は `sandbox().exec(["python3", "/tmp/eops_client.py"], input=<JSON 文字列>)`．JSON にはホストが `op` と `headers`（`x-database-id` とコンテキスト用ヘッダ）を入れる
- 結果は MCP の `content` のテキストをつないで返す．`isError` と JSON-RPC のエラーは `ToolError` にする
- 中継スクリプトが `ok: false` を返したら，`error_type` を問わず `RuntimeError` を出す．`sample.error` に記録され，その設問は無回答になる
- 実行関数の中の `sandbox().exec` が出す `SandboxUnavailableError` と `TimeoutError` も，`RuntimeError` に変えて出す（Inspect はそのままだとツールのエラーとしてモデルに返す）

### エージェント

- エージェントは `react(prompt=None, submit=False, tools=<MCP のツール>, compaction=...)`
  - `prompt=None` にして，react のデフォルト system メッセージは入れない
  - `submit=False` なので，ツールを呼ばない応答が来たら終了する．
- system_prompt を system メッセージ，user_prompt を user メッセージにする（公式実装は `instruction.md` に1つにまとめている）
- 1ターンは「モデルの応答1回とそのツール呼び出しおよび実行結果」とする．上限は100ターンで，`Task(turn_limit=100)` を既定値にする（simpleqa_verified の `message_limit=50` と同じく Task に持たせる．`--turn-limit` で上書きできる）
  - 上限に達したらその時点の DB の状態を採点する
- compaction は `CompactionEdit(threshold=0.9, keep_thinking_turns=1, keep_tool_uses=5, keep_tool_inputs=True)`（browse_comp，simpleqa_verified，japanese_simpleqa と同じ設定）

### 採点

- verify.py と同じく，`_value`（`data` / `rows` / `result` を順にたどり，要素1つなら中身を取る）と `_compare`（`equals` / `greater_than` / `less_than` / `contains`）で判定する
- `database_state` 以外の verifier（`response_check`，`tool_execution`）は v1.1 に無いので，未対応として失敗にする
- 初期化に失敗したサンプルは採点しない（`sample.error` で残す）

## 検証すること

1. リソースの確認．296問を読み込み，全問で seed SQL が存在すること，`gym_servers_config` の MCP サーバが1つであること，各設問の compose の MCP サーバのイメージの digest が `docker/<domain>/Dockerfile` と一致すること，`restricted_tools` が空であることを確かめる
2. 何もしないモデル． `mockllm/model` で全296問を処理．初期化（`selected_tools` と `tools/list` の一致を含む）・ツール一覧・採点がエラーなく通ることと，依頼拒否が正しい設問だけが正解になること，を確かめる
3. ツールの網羅．3ドメインのツール（計271）すべてについて，`ToolParams` が作れることを確かめる
4. スモークテスト．指定されたモデルを測定して，紹介記事にある公式スコアと比較する．指定されたモデルは "エージェント型タスク評価の検証" を参照すること．
5. 解けない設問の確認．スモークテストでどのモデルも解けなかった設問を適当に抽出して，人手で確かめる
6. MCP サーバのエラーの集計．スモークテストの結果をもとに，ツールごとに MCP サーバのエラー（HTTP 500，例外）を数えて，特定のツールや引数に偏っていないかを見る．エラーが頻発するツールは実装が壊れている可能性があるため．

以上
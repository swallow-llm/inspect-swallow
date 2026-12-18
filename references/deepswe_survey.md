# DeepSWE 1.1 実装計画

初版: 2026-10-26

## 概要

- Datacurve が 2026-05-26 に公開したコーディングエージェント評価ベンチマーク（[arXiv:2607.07946](https://arxiv.org/abs/2607.07946)） の v1.1
- 113タスク / 91リポジトリ / 5言語（TypeScript 35, Go 34, Python 34, JavaScript 5, Rust 5）
- 既存 issue の流用ではないオリジナルタスクなので，汚染・リークに強い．PyPIやnpmなどのpackage indexから正解を持ってこられない．
- Long-horizon task であり，参照解 ground-truth は SWE-bench Pro の5.5倍 のコードを編集する
- 公式リーダーボードは Pier（独自の Harbor 拡張）＋ mini-swe-agent で測定している．我々の実装はハーネスが異なるので直接比較はできないが，Harborのタスク定義をそのまま使うので近い結果になるはず

## 配布形態

| チャネル | 内容 |
|---|---|
| Harbor hub `datacurve/deep-swe-1-1` | v1.1．digest `sha256:5affcd534fd9...`，113問．**実装対象** |
| Harbor hub `datacurve/deep-swe` | v1.0．digest `sha256:aaa82ceb8404...` |
| inspect_harbor `datacurve_deep_swe_1_1` | inspect_harbor 公式の Inspect タスク |
| GitHub `datacurve-ai/deep-swe` | v1.0.0 タグのみ（2026-08-26 時点） |

## v1.1 のタスク構造

hub から全113問を取得して確認した．全問が同じ構造なので，問題ごとの特別扱いは要らない．

| 項目 | 値 |
|---|---|
| Sandboxイメージ | `public.ecr.aws/d3j8x8q7/swe-bench-202605:<id>-v1.1`（prebuilt） |
| 提出物 | `[[verifier.collect]]` が `git diff --binary <base> HEAD` を `/logs/artifacts/model.patch` に書く仕組み．つまり **コミットされた変更だけが採点される**．タスク指示文 instruction.md にも「新しいブランチで作業してすべてコミットせよ」と明記されている |
| verifier | 採点専用の verifier イメージを使用する．verifier イメージは問題を解くときのイメージに `tests/` を追加したもの |
| 採点 | `tests/grader.py` が model.patch → test.patch の順に当てて実行し，`reward.json` を書く．model.patch が当たらなければ 0点 |
| ネットワーク | `[agent]` と `[verifier]` の両方が `network_mode = "no-network"`．`[environment]` には指定がない |
| リソース | 全問 2 CPU / 8 GB / 20 GB disk |
| 制限時間 | agent 5400秒，verifier 1800秒，build 1800秒 |
| 参照解 | `solution/solve.sh` が solution.patch を当て，新ブランチでコミットまでする |

v1.0 からの主な変更は，separate verifier，grader.py による CTRF 形式の採点，イメージの差し替え，ネットワーク指定の段階別化．

## 前提として完了したこと

- **SWE-bench Pro を inspect_harbor v1.0 ベースに載せ替えた**（ブランチ `refactor/swebench-pro-inspect-harbor-v1`）．inspect_harbor v1.0.0 を共通モジュール `src/inspect_swallow/_harbor/` に複製し，`harbor` 依存を削除した．DeepSWE はこのモジュールを使う
- **Daytona の上限を 1サンドボックス 4 vCPU / 10 GiB RAM / 30 GiB disk に引き上げてもらった**（2026-10-28，SDK で確認済み）．ダッシュボードの Sandbox Limits によれば，storage は ephemeral なら 30 GiB，ephemeral でなければ 10 GiB．vCPU とメモリは ephemeral の有無に関係しない．`ephemeral=True` と `auto_delete_interval: 0` のどちらでも 30GB を作れることを確認した

## 実装計画

ブランチは `feature/deepswe`（`refactor/swebench-pro-inspect-harbor-v1` から分岐）．refactor の PR に変更が入ったら rebase する．

### 共通モジュール `_harbor/` の変更

ネットワークを段階別に扱う．

- agent と verifier のそれぞれについて，実効値を「段階側の指定，なければ `[environment]` の値」で決める
- 両方とも `no-network` なら，コンテナ全体を `network_mode: none` にする．Daytona では `network_block_all` になる．DeepSWE はこのケース
- agent と verifier で実効値が異なるタスクは，同じコンテナの途中でネットワークを切り替えられないので，ローダーでエラーにする
- cais/swebenchpro は段階側に指定がないので挙動は変わらない．変更後に 731問の読み込みが一致することを確かめる
- 上流 PR #200 の docker 用の再接続処理は取り込まない（Daytona では使えない）

採点は `_harbor/scorer.py` をそのまま使う（collect hook → base commit へのリセット → 同一コンテナで test.sh）．

verifier が採点までたどり着かなかった場合は，例外を送出して採点対象外にする（swallow-evaluation-agentic-private のエラーハンドリングガイドにある「採点の前提が満たされない致命的なエラー」）．eval-retry で回答からやり直す．

- reward が -1
- reward ファイルがない，または壊れている（現状どおり）
- verifier のタイムアウト（現状どおり．SWE-bench Pro と同じ）

-1 を例外にするのは DeepSWE だけ．`harbor_scorer` の引数で有効にする．SWE-bench Pro の test.sh は 0 か 1 しか書かない．

### ベンチマーク本体 `src/inspect_swallow/deep_swe/`

| ファイル | 内容 |
|---|---|
| `task.py` | `deepswe_v1_1` タスク．引数は swebench_pro と同じ構成（ref，名前フィルタ，n_tasks，override_*，compose_extensions）．`working_limit` の既定を 5400秒にし，run config で上書きできるようにする．制限は working_limit だけで，message_limit は設けない |
| `solvers.py` | SWE-bench Pro と同じく `swe_bench_agent_with_inspect_tool_support` を使う．python / bash_session / text_editor と CompactionSummary はそのまま，update_plan を追加．プロンプトの「commit は不要」を消し，instruction.md のコミット指示に従わせる．イメージには git のユーザーが未設定（`git commit` が失敗する）なので，最初に `git config --global` でダミーのユーザーを設定する |
| `eval.yaml` | バージョン 1-A，113問，`requires_internet: false` |
| `README.md` | 公式 DeepSWE との差分（下記）を書く |
| `_registry.py` | `deepswe_v1_1` を登録 |

disk は宣言どおり 20GB を渡す．10 GiB を超える storage は ephemeral なサンドボックスでしか使えないので，タスク側で `x-daytona.ephemeral: true` を既定にする．run config での指定漏れで全サンプルが作成エラーになるのを防ぐため．ephemeral は停止すると削除されるので，`x-daytona.auto_stop_interval: 120` も既定にする．どちらも `compose_extensions` で上書きできる．

### README に書く公式 DeepSWE との差分

- エージェント．python / bash_session / text_editor / update_plan の4ツールで動き，文脈が長くなると要約して圧縮する．開始時に git のユーザーを設定済みにする
- 制限時間．90分を，モデルの応答とツール実行にかかった時間で数える．レート制限などの待ち時間は含めない
- 採点環境．公式は採点用に新しいコンテナを立てるが，こちらはエージェントのコンテナで repo を作業前の状態に戻してから採点する．gitignore されたファイル（node_modules など）と repo の外への変更は採点時にも残る
- 採点．エージェントが書いたテストファイルのうち隠しテストと衝突するものを除いて採点し，pytest は収集エラーで中断しない．エージェントのテスト変更で誤って不正解になるケースを防ぐため（下記）

## 既知の不具合への対策

DeepSWE v1.1 にはエージェントがテストをいじることで誤って不正解になるケースがある：

1. エージェントが独自に書いたテストが本来のテスト（隠しテスト）の名前と衝突する場合
2. エージェントがテストファイルの中に書いたヘルパー関数が隠しテストの上書きで消されてしまう場合

詳細は Epoch AI のレポート [Benchmark Review: DeepSWE v1.1](https://epoch.ai/benchmarks/deepswe/review) を参照．  
Epoch AI は113問中23問で誤った不正解を確認しており，うち18問がこの2つによる．

我々の独自実装で，これらの不具合を直す．公式の採点とずれることは許容する．

### 原因

`tests/grader.py` は model.patch を当てたあと，test.patch が触るファイルだけを base に戻してから test.patch を当てる．test.patch と重なるファイルへのエージェントの変更は消え，重ならないファイルへの変更は残る．この「一部だけ消える」ことが原因：

壊れたファイルがどこまで道連れにするかは，言語とテストランナーで決まる：

| 言語・ランナー | 道連れの範囲 | 対応 |
|---|---|---|
| Go（`go test`） | パッケージ（＝ディレクトリ）全体．1ファイルでもコンパイルできなければ，そのパッケージの全テストが結果なしになる | 直す |
| Python（pytest） | 実行全体．収集時にエラーが出ると既定で全体を中断する．test.sh の多くは `pytest tests/` のようにディレクトリごと渡している | 直す |
| Rust（cargo nextest） | crate 全体 | 対象外（5問のみ） |
| Deno（`deno test`） | 実行全体．型チェックに失敗すると何も実行しない | 対象外（ごく一部） |
| Jest / Vitest | そのファイルだけ | 対象外（起きない） |

Epoch AI が挙げた15問は，Go が14問（1 と 2 の両方），Python が1問（returns-validated-error-accumulation，隠しテストの `__init__.py` によるモジュール名の衝突）．結果を出さないテストは失敗扱いになり，0点になる．

### 直し方

grader.py には手を入れない．採点前に model.patch を加工し，Python では pytest に `--continue-on-collection-errors` を足す．

採点はホワイトリスト（config.json の f2p / p2p）に載ったテスト ID だけで決まる．エージェントが新しく書いたテストはホワイトリストに載りえないので，そのファイルを落としたり失敗させたりしても点数には影響しない．

#### Go

- test.patch が触るディレクトリにある，エージェントの `*_test.go` の差分を model.patch から落とす．隠しテストのパッケージには元のテストと隠しテストだけが並ぶので，1 と 2 のどちらも起きない
- `_test.go` は Go コンパイラの規則で，`go test` のときだけコンパイルされ本体からは参照できない．名前だけで正確に判定でき，落としても実装は壊れない

#### Python

- エージェントのテストファイル（`test_*.py`，`*_test.py`）のうち，モジュール名（拡張子なしのファイル名）が隠しテストと衝突するものを model.patch から落とす．照合先は次の2つ．1 を防ぐ
  - test.patch の `test_*.py` / `*_test.py` ファイルのモジュール名
  - test.patch が `__init__.py` を置くディレクトリの名前（パッケージ名）．returns のように，ファイルとパッケージの名前が衝突する場合を捕まえる
- 照合をテスト名のファイルに限るのは，test.patch に `__init__.py` や `conftest.py` もあるため．ファイル名だけで照合すると，エージェントが本体に書いた `__init__.py` まで落としてしまう
- pytest に `--continue-on-collection-errors` を足す．ヘルパーを失ったエージェントのテストファイルは収集エラーになるが，そのファイルだけが失敗し，残りのテストは実行される．2 を防ぐ
  - Python 34問のうち23問は，test.sh が `PYTEST_ADDOPTS="-p no:cacheprovider --junitxml=..." bash /app/test.sh base` のようにコマンドの直前で代入している．外から渡した `PYTEST_ADDOPTS` はこれに上書きされて届かない（2026-11-10 に hub の v1.1 で確認）
  - そこで，scorer が tests/ を `/tests` にコピーした直後に，`/tests/test.sh` の `PYTEST_ADDOPTS="` を `PYTEST_ADDOPTS="--continue-on-collection-errors ` に置き換えて書き戻す．ホストのキャッシュは変えない．公式の採点を行うときは元の test.sh を置き直す．残り11問は pytest を直接呼ぶので，環境変数 `PYTEST_ADDOPTS` で渡す
  - 収集エラーになったファイルのテストは結果が出ないので，ホワイトリストのテストが入ったファイルなら従来どおり失敗になる．この変更で失敗が合格に変わるのは，ホワイトリストのテストを含まないファイルが収集エラーを起こしていた場合だけ

#### 共通

- solution.patch が触るファイルは落とさない．onedump と expr の参照解が既存の `_test.go` を変更しているほか，`mobly/base_test.py` のように名前がテストらしい本体コードがあるため．除外リストはタスクの読み込み時に solution.patch から作る
- 落とした差分は score の metadata に記録する

実装は `_harbor/scorer.py` の `harbor_scorer` に引数を3つ足し，DeepSWE 側から渡す．model.patch を加工する関数，コピー後の `/tests/test.sh` を書き換える関数，verifier に渡す環境変数の3つ．swebench_pro は何も渡さないので挙動は変わらない．

対象外とするもの：

- Rust / Deno / Jest / Vitest．本測定のあと，FAIL したサンプルの verifier ログで，エージェントのテストファイルが原因のコンパイルエラーや型エラーがないかを確認する．起きていたら対処を考える
- Python の `conftest.py` の干渉．エージェントが隠しテストと同じディレクトリに置いた `conftest.py` は隠しテストにも効くが，Epoch AI の例にはなく，落とす判定も難しい
- Epoch AI の残り5問（生成物の再ビルド漏れ，テスト ID のずれ，指示文にない要件）．原因が違う
- 解けない設問の除外はしない．Epoch AI の調査は 20% に達した時点で打ち切られており，網羅的な一覧がないため

### 効果の確認

採点時に，同じコンテナで公式の採点（加工しない model.patch，環境変数なし）も行い，結果を score の metadata に記録する．スコアは修正版の採点結果とする．測定後に両者が食い違うサンプルを数え，修正の効果とする．

- 公式の採点も行うのは，model.patch から差分を落としたサンプルと Python のタスクだけ．それ以外は両者が一致するので省く
- どちらの採点も直前に repo を base に戻すので，互いに影響しない．gitignore された `__pycache__` などは残るが，pyc はソースの更新時刻で作り直され，test.sh は `-p no:cacheprovider` で pytest のキャッシュを使わない
- この2回目の採点は効果を数えるためだけのもの．本測定で効果を数え終えたら削除する

## 検証すること

正しく実装できたかを検証するために，以下の作業を行う．  

1. **オフライン確認．** 113問を読み込み，compose 設定に `network_mode: none` と disk が入ることを確かめる．swebench_pro の 731問が変わっていないことも確かめる
2. **ネットワーク遮断の実測．** Daytona で `network_mode: none` が機能すること，その一方で inspect tool が注入できることを確認する
3. **oracle 全113問．** 参照解で 1.0 になるかを見る．採点の仕組み全体の健全性確認で，disk 20GB で足りるかもここで分かる．model.patch の加工が参照解を一切落とさないこともここで確かめる．参照解では公式の採点結果も 1.0 になり，修正版と一致することも確かめる
4. **モデルで PoC．** `openai/gpt-5.6-luna`（high）で全問解かせて，エージェントが実際にコミットするか（未コミットは 0点）を確認する．Epoch AI が挙げた問題（Go の onedump-dump-encryption-pipeline，Python の returns-validated-error-accumulation など）を含め，加工が働くこと，その問題で metadata に公式の採点結果が記録されることも確かめる
5. **本測定．** 以下のモデルおよびAPIプロバイダを用いて，スコアを測定する．コストを抑えるため，N=1で評価する．[公式リーダーボード](https://deepswe.datacurve.ai/)との再現性を見る．終わったら metadata の公式の採点結果と比べて修正の効果を数える（「効果の確認」）
   * GPT-6-Astra 推論high, OpenAI（公式 73%±3%）
   * DeepSeek-v4 Pro 推論max, OpenRouter（公式 63%±6%）
   * Claude Sonnet 5 推論medium, OpenRouter（公式 40%±3%）
   * GPT-5.6-Luna 推論high, OpenAI（公式 44%±3%）

   OpenRouter ではプロバイダを1つに固定し，`allow_fallbacks: False` を指定する．

   公式の試行回数は明記がないが，1設定・1問あたり4回と推定される（Claude Fable 5 の 2,260 試行 ÷ 113問 ÷ 5設定）．N=1 の誤差はこれより大きい．

## 未確認事項

- disk 20GB で全問が動くか（イメージサイズとビルドキャッシュ次第）．足りなければ 30GB まで上げられる
- kcp-go の既定ブランチは `master` で，instruction の「main から新しいブランチを切れ」と食い違う．エージェントの挙動を PoC で確認する
- inspect-harbor が採用している同一コンテナ近似は問題ないか．gitignore されたファイルや `/app` 外の変更が採点に影響するタスクがあるとダメ
- 同一コンテナ近似で reward が -1 になる頻度．エージェントが `node_modules` やツールを壊すと，公式では起きない -1 になる．PoC で -1 になったサンプルの原因を確認する
- verifier の実測時間（Rust / Go のビルド）は十分か
- returns-validated-error-accumulation で実際に衝突するファイル．Epoch AI のページに書かれていないので，ファイルとパッケージの名前の衝突は推定
- `-n 4`（pytest-xdist）で並列実行するタスクで `--continue-on-collection-errors` が効くか
- `--continue-on-collection-errors` が実際に pytest に効いているか．test.sh の書き換えと環境変数で届くはずだが，oracle と PoC の verifier ログで確かめる

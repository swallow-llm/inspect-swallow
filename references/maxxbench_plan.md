# MaxxBench 実装計画

初版: 2026-11-08

## 概要

- Unlap Labs（Gavin Lo, Justin Lo）が 2026-10-20 に公開したベンチマーク．論文は未公開で，[解説記事](https://maxxbench.unlap.ai/research/why-maxxbench/) と [GitHub](https://github.com/unlap-labs/maxxbench) だけがある
- DeepSWE v1.1 の feature 実装タスク 89問について，指示文または初期コードを少しだけ変えている（例: 出力ファイル名を小文字にする，タイムスタンプを UTC の `Z` 付きにする）．参照解の差分は中央値で 17行（3.5%）しか増えない
- 隠しテストも変更後の要件に合わせて書き換えてある．元の DeepSWE の解答を思い出して書くと落ちる．DeepSWE でほぼ同点（約74%）のモデルが MaxxBench では 20pt 以上離れる，というのが主張
- 公式の測定は Pier 0.3.1 ＋ mini-swe-agent．エージェントのループと API キーがコンテナ内にあり，一部のモデルはキーを使って外部 LLM から元の DeepSWE の解答を取ってきていた（DeepSeek V4.1 Flash max で 178試行中 20回）

## 結論: 設問の入れ替えだけでは済まない

DeepSWE の実装（`_harbor/` ＋ `swe_bench_agent_with_inspect_tool_support`）はほぼそのまま使える．ただし次の3点で DeepSWE とは違う実装が要る．

1. **配布形態．** Harbor hub に載っておらず，prebuilt イメージもない．GitHub のタスクディレクトリから Dockerfile をビルドする形式．イメージを事前にビルドし，ghcr.io で公開する
2. **base commit．** 39問は Dockerfile で `.git` を消して root commit を作り直している．task.toml の `base_commit_hash` はコンテナ内に存在しないので，今の `_harbor/scorer.py` のリセットが失敗し，正しい解答でも 0点になる．エージェントの起動前に HEAD を記録し，そこへリセットする
3. **採点の不具合対策．** MaxxBench の grader.py には Go のテスト衝突対策がすでに入っている．DeepSWE 用に作る model.patch 加工のうち Go の部分は持ち込まない

テストリークについては追加の対策は要らない（「テストリーク」の節）．

## 配布形態とタスク構造

GitHub `unlap-labs/maxxbench` の `1a0df5e`（2026-10-21）を全89問について確認した．

| 項目 | DeepSWE v1.1 | MaxxBench |
|---|---|---|
| 配布 | Harbor hub `datacurve/deep-swe-1-1` | GitHub のみ．`tasks/manifest.json` にファイルのハッシュあり |
| イメージ | prebuilt（`swe-bench-202605:<id>-v1.1`） | Dockerfile からビルド．78問は `mars-base` から upstream を `git clone`，11問は DeepSWE のイメージを継承して git 履歴だけ作り直す |
| ビルド時の外部依存 | なし | GitHub の clone，`npm install`，`go mod download`，`pip install` など．テスト用 reporter はバージョン固定だが，Python の一部タスクは pytest や hypothesis などをバージョン無指定で入れる |
| git 履歴 | upstream の履歴 | 39問は `.git` を消して単一の root commit．50問は upstream の履歴を残し，base より先と他ブランチ・タグを削除 |
| collect | `git diff --binary <base> HEAD` | 53問は同じ形式．36問は `git add -A && git diff --cached` で，**未コミットの変更も採点される** |
| ネットワーク | agent / verifier とも `no-network` | 同じ |
| リソース | 2 CPU / 8 GB / 20 GB | 同じ |
| agent の制限時間 | 5400秒 | **10800秒** |
| verifier | separate．`tests/Dockerfile` が `tests/` を足す | 同じ．ただし `BASE_IMAGE` にビルドしたイメージを渡す（`run.py` が差し込む） |
| grader.py | 共通 | 88問が共通，vulture だけ別版．Go の隠しテストの識別子を付け替えて衝突を避ける処理が入っている．vulture 版はエージェントのテストファイルを base に戻す |
| 言語 | TS 35 / Go 34 / Py 34 / JS 5 / Rust 5 | Go 28 / Py 27 / TS 26 / JS 5 / Rust 3 |

## 実装計画

ブランチは `feature/maxxbench`．DeepSWE v1.1 の実装（`feature/deepswe`）が main に merge されたあと，main から分岐する．`_harbor/` の変更は DeepSWE のものをそのまま使い，MaxxBench が足す変更は DeepSWE の挙動を変えない形にする．

### イメージの事前ビルドと公開

- ビルドスクリプトを置き，89問の `environment/Dockerfile` を `linux/amd64` でビルドして ghcr.io に public で push する．タグは `ghcr.io/swallow-llm/maxxbench:<task-id>-1a0df5e`
- push 後に，task-id ごとの `image@digest` を `images.json` に書き，パッケージに同梱する
- 公開するのは環境イメージだけ．verifier イメージ（`tests/` 入り）は同一コンテナで採点するので不要
- ghcr.io の準備．push には classic PAT（`write:packages`）が要る．最初の push 後は private なので，package を一度だけ public にする．他のオペレータが push できるよう package の権限にチームを追加する．上限は1レイヤー10 GB・アップロード10分（ベースイメージの最大レイヤーは 1.1 GB）
- oracle の前に固定する．oracle 以降の検証と本測定は，すべて ghcr.io のイメージで行う
- 事前ビルドする理由は再現性．Daytona は Dockerfile から作ったイメージを24時間キャッシュするので，1回の測定の中での効率はほとんど変わらない
  - キャッシュが切れるたびに作り直される．バージョン無指定の pip install，`npm install`，upstream の `git clone` の結果が変わると，測定日の違うモデル同士で環境がずれる
  - upstream リポジトリが消えたり履歴を書き換えたりしても再現できる
  - キャッシュの有無が runner と時刻で決まり，オペレータの間で共有される状態にならない
- 中身は upstream の公開コードと MaxxBench の公開ファイルだけで，ライセンスはすべて permissive（PROVENANCE.md）．再配布できる

### 共通モジュール `_harbor/` の変更

- **イメージの差し替え．** ローダーに task-id → `docker_image` の上書きを渡せるようにする．上書きがあれば Dockerfile をビルドせずにそのイメージを使う
  - 39問の task.toml には `docker_image` として元の DeepSWE のイメージが書かれている．公式は `--force-build` でこれを無視して Dockerfile からビルドする．今の converter は `docker_image` があればそれを使うので，上書きしないと元の DeepSWE の環境でエージェントが動く
  - MaxxBench では全89問に上書きを必須にし，`images.json` に載っていないタスクはローダーでエラーにする
- **リセット先の記録．** エージェントの起動前に repo で `git rev-parse HEAD` を実行し，store に記録する．`harbor_scorer` に引数を足し，指定されたときだけ `base_commit_hash` ではなくこの commit へリセットする．MaxxBench だけが指定する
  - 39問では `base_commit_hash` がコンテナ内にない．`git checkout -f` が失敗しても警告だけで採点が続き，grader.py が `HEAD`（エージェントの最新コミット）を base とみなす．model.patch が当たらず 0点になる
  - 記録とリセットは同じコンテナの中で行うので，root commit の SHA がビルドごとに変わっても関係ない．記録はホスト側にあり，エージェントが書き換えられない
  - 採点時に `git rev-list --max-parents=0 HEAD` で root を探す方法は，エージェントが orphan ブランチや `git init` で履歴を作り直すと壊れる
  - エージェントが `.git` を消すなどで記録した commit がなくなった場合はリセットできないが，公式の collect も差分を取れず 0点になる
- swebench_pro と DeepSWE は指定しないので，従来どおり `base_commit_hash` へリセットする

### ベンチマーク本体 `src/inspect_swallow/maxxbench/`

| ファイル | 内容 |
|---|---|
| `task.py` | `maxxbench` タスク．GitHub の `1a0df5e` を `_harbor` のキャッシュに取得し，`tasks/manifest.json` のハッシュを確かめてから読み込む．引数は deepswe_v1_1 と同じ構成．`working_limit` の既定は 10800秒 |
| `images.json` | task-id → `image@digest` |
| `solvers.py` | DeepSWE の solver をそのまま使う（git ユーザーの設定を含む） |
| `eval.yaml` | バージョン 1-A，89問，`requires_internet: false` |
| `README.md` | 公式との差分 |
| `_registry.py` | `maxxbench` を登録 |

`x-daytona.ephemeral` と `auto_stop_interval` の既定は DeepSWE と同じにする．

### 採点の不具合対策

- Go: MaxxBench の grader.py が隠しテストの識別子を付け替えて衝突を避けるので，DeepSWE 用の `*_test.go` 削除は渡さない．渡すと grader の付け替えが働く前にエージェントのテストが消え，公式との差が増えるだけ
- Python: grader.py に収集エラーの対策はない（test.sh にも `--continue-on-collection-errors` はない）．DeepSWE と同じ Python の加工（モジュール名が衝突するテストファイルの除外，`--continue-on-collection-errors` の追加）を渡す．model.patch の加工は Python の分だけを渡すので，DeepSWE 側で Go と Python が1つの関数にまとまっていたら，MaxxBench の実装時に分ける．DeepSWE と同じく，加工したサンプルでは公式の採点結果も metadata に記録する
  - 27問のうち20問は test.sh が `PYTEST_ADDOPTS` をコマンドの直前で代入しているので，`/tests` にコピーした直後の test.sh を書き換えて足す．残り7問は環境変数で渡す．DeepSWE と同じ仕組みで済む
  - MaxxBench の grader.py とは衝突しない．共通版（88問）は Python に何もしない．vulture 版はエージェントのテストファイルを base に戻すので，除外と重なるが結果は同じ
  - 採点はホワイトリストのテスト ID だけで決まり（`parse_junit` → f2p / p2p の照合），収集エラーの記録は ID が合わないので無視される
  - 参照解がテストらしい名前のファイルを触るのは mobly（`mobly/base_test.py`）と textual-kitty-key-phases（`tests/test_xterm_parser.py`）．solution.patch のファイルは落とさない規則で守られる
  - Epoch AI が挙げた Python の問題（returns）は MaxxBench に入っていない
- 隠しテストの書き換えで新たに入った不具合は，oracle と PoC で見つかったものだけ扱う

## テストリーク

DeepSWE と違う対策は要らない．

- MaxxBench が問題にしたリークは，エージェントがネットワークや API キーを使って元の DeepSWE の解答を取ってくること．こちらのハーネスはループと API キーがホスト側にあり，サンドボックスは `network_mode: none`．記事が推奨する構成（ホスト側のキー，`--network none`，`docker exec` 相当）をすでに満たしている
- git 履歴からの漏洩は MaxxBench 側で対策済み（root commit の作り直し，または base より先の履歴の削除）．事前ビルドしたイメージにもそのまま残る
- 隠しテストはエージェントの終了後にコンテナに入れるので，採点の同一コンテナ方式でも見えない
- モデルが学習で覚えた DeepSWE の解答を書くことは，MaxxBench が測りたいもの自体なので防がない
- 公開するイメージは GitHub にある内容を超えない

その代わり，公式リーダーボードとは条件が違う．公式の測定ではキーを使った外部 LLM への問い合わせができたので，その分の得点や失点が公式の値に混ざっている．README に書く．

## README に書く公式 MaxxBench との差分

- DeepSWE と同じ差分（エージェント，制限時間の数え方，同一コンテナでの採点，Python の加工）
- イメージは事前ビルドしたものを使う．公式は毎回ビルドする
- エージェントはネットワークにも API キーにも触れない．公式では外部 LLM に問い合わせられた

## 検証すること

1. **ビルドと公開．** 89問すべてがビルドできることを確かめる．失敗したタスクは原因を調べる（upstream の消失，依存の変化）
2. **オフライン確認．** 89問を読み込み，compose に `image@digest`，`network_mode: none`，disk が入ることを確かめる．deepswe_v1_1 と swebench_pro の読み込みが変わっていないことも確かめる．各イメージの起動時の HEAD が，collect の差分の起点（root commit または task.toml に書かれた SHA）と一致することも確かめる
3. **oracle 全89問．** 参照解で 1.0 になるか．39問の HEAD 記録によるリセットと，`git add -A` 形式の collect 36問がここで確かめられる．`base_commit_hash` へのリセットに戻すと 39問が 0点になることも確かめる
4. **元の DeepSWE の参照解．** DeepSWE v1.1 の solution.patch を MaxxBench の環境に当てて採点し，変更したテストで落ちることを確かめる．落ちないタスクは変更が採点に効いていない
5. **モデルで PoC．** `openai/gpt-5.6-luna`（high）で全問．3時間の制限で完走するか，コミットの有無で結果が変わらないかを見る
6. **本測定．** DeepSWE と MaxxBench の両方の公式値があるモデルを使う．DeepSWE の結果は同じ89問に絞って比べる（113問全体と89問を比べると差が小さく見える，という指摘が [Issue #1](https://github.com/unlap-labs/maxxbench/issues/1) にある）．89問の task-id はすべて DeepSWE v1.1 と同じ（task.toml の name も `datacurve/<task-id>`）なので，deepswe_v1_1 の名前フィルタに一覧を渡せばよい
   * GPT-6-Astra 推論high, OpenAI（公式 DeepSWE 74.1% → MaxxBench 71.9%）
   * GPT-5.6-Luna 推論high, OpenAI（公式 67.2% → 46.1%）

## 未確認事項

- Daytona からの pull がレート制限に当たらないか（89イメージ × 並列数）．ghcr.io の匿名 pull の制限は公式に書かれていない
- 選ばれた89問は記事で「中程度の長さの feature 実装」とされているだけで，除外の基準は書かれていない
- 記事にある判定の分類（Test guesses，Bypassed など）と隠しテストへの言及頻度は，軌跡を人手か LLM で分類したもの．実装の対象外とする
- vulture の別版 grader とその他88問の差が，採点結果に影響するか
- python-statemachine-state-data-scoping は `-n 4`（pytest-xdist）で実行する．`--continue-on-collection-errors` が xdist の下で効くか

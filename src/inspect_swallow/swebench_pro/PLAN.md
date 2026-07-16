# SWE-bench Pro カスタムタスク 実装方針

ブランチ: `feature/swebench-pro-custom-task`

## 背景

`inspect_harbor/cais_swebenchpro` を利用した評価 (in `swallow-evaluation-agentic-private`) で以下の課題が見つかった:

1. **agentic loop を mini-SWE-agent に変更したい** — 現状は `inspect_harbor` がハードコードしている Inspect-AI 標準の `react()` ソルバーが使われている。
2. **Daytona サンドボックスのディスク不足で verifier が失敗する** — `RewardFileNotFoundError` (`No reward file found ... Test script exit code was 1`)。実体は sandbox 内 `No space left on device`。
3. **その他、実行して見つかったバグへの対処**

これらは `harbor`(パッケージ本体)にバグがあるわけではなく、`inspect_harbor` / `inspect_sandboxes` という薄いラッパー層の実装ギャップに起因する。`DEVELOPMENT_GUIDE.md` の方針(`inspect-harbor` 等を依存関係に追加せず、最小限のコードを複製してカスタマイズする)に従い、`inspect_harbor` の該当コードを本パッケージに複製し、そこでカスタマイズする。

## 前提として確認済みの事実

### アーキテクチャ

`inspect_harbor/cais_swebenchpro` タスクは実際には3パッケージ構成:

| パッケージ | 役割 | 今回の関係 |
|---|---|---|
| `inspect_harbor` | Inspect-AI ↔ Harbor の接着層。`_harbor/{task,converters,scorer,sandbox_utils}.py` (~600行) が本体 | **複製してカスタマイズする対象** |
| `harbor` | データセットのダウンロード・パース・verifier 実行。バグなし | 引き続き通常の pip 依存として使う(fork 不要) |
| `inspect_sandboxes` | Daytona/Modal 等のサンドボックスプロバイダ実装 | disk 転送のギャップがあるが、**fork しない**(後述) |

`inspect_harbor` の `harbor()` タスク関数 (`_harbor/task.py`) は:
```python
Task(
    dataset=samples,
    solver=react(tools=[bash(...), python(...), update_plan()], compaction=CompactionEdit()),
    scorer=harbor_scorer(),
)
```
つまり harbor 自体のエージェントループ (`harbor/agents/installed/mini_swe_agent.py` 等) はこのパイプラインでは**一切使われていない**。mini-SWE-agent 化は `solver=` を差し替えるだけで完結する。

### cais/swebenchpro を選んだ理由

`cais/swebenchpro` と `scale-ai/swe-bench-pro` は同一データセット (upstream: `scaleapi/SWE-bench_Pro-os`, arxiv:2509.16941) の異なるパッケージング。cais 版は git 履歴隔離 + ネットワーク遮断による anti-exploitation 対策が入っている。無加工版 (`scale-ai/swe-bench-pro`) には実証済みの深刻なリーク脆弱性がある(Poolside の報告により全イメージで100%悪用成功、Cursor の追試で Opus 4.8 Max の成功の63%がチート由来と判明)。よって **cais 版を使い続ける方針とし、disk 問題は harness 側で解決する**。

### Disk 不足の根本原因

- タスク側 (`task.toml`) は `storage_mb: 10240` (10GB) を要求している。
- `inspect_harbor` の `converters.py` は `override_cpus`/`override_memory_mb`/`override_gpus` は forward するが、`storage_mb` 系は一切見ていない。
- **`inspect_sandboxes` の Daytona 実装 (`daytona/_compose.py` の `_service_to_resources()` / `apply_daytona_extensions()`) が `cpu`/`memory`/`gpu` しか `Resources` に積んでおらず、disk が常に無視される。** `x-daytona.resources` の公式ドキュメント (`references/inspect_sandboxes_daytona.md`) 上も disk は存在しない。
- 結果、Daytona はデフォルトの **3GiB**(実測。当初「5GBくらい」と見積もっていたが誤り)でサンドボックスを作成する。cais 版のスコアリング処理(隔離していた git 履歴を復元する)が大きいリポジトリ(例: `gravitational/teleport`)で超過し、`No space left on device` → verifier が reward file を書けず exit code 1 → `RewardFileNotFoundError`。
- 契約している Daytona tier のリソース上限は問題にならないことを確認済み。

### 解決策の変遷(resize API は使えなかった)

1. **最初に試した案(失敗)**: Daytona SDK の `Sandbox.resize(Resources(disk=N))` で作成後にディスクを拡張する `@solver` を実装。しかし実機検証で `DaytonaNotFoundError: Cannot POST /api/sandbox/{id}/resize` が発生。生の `daytona_sdk` で最小構成でも同じ 404 が再現し、full-access API key でも変わらず(権限の問題ではない)。resize 機能自体は Daytona の changelog 上は 2026年1月リリース済みとされるが、トラッキング issue [daytonaio/daytona#2381](https://github.com/daytonaio/daytona/issues/2381) が未だ Open なままで、この組織/環境ではまだ有効化されていない可能性が高い。→ **resize ベースの `ensure_daytona_disk` solver は削除した。**
2. **採用した案: 作成時に `Resources(disk=N)` を渡す。** ただし `CreateSandboxFromSnapshotParams(snapshot=None, resources=...)`(デフォルトスナップショット使用)経由では disk が無視されることも実機で確認済み。一方 **`CreateSandboxFromImageParams(image=..., resources=Resources(disk=N))`(Dockerfile/image からビルドする経路)では disk が正しく反映される**ことを実機で確認した(`disk=10` を指定して実際に `disk=10` のサンドボックスが作成された)。
   - cais/swebenchpro の全731タスクは Dockerfile のみ(docker-compose.yaml 無し)なので、`inspect_sandboxes` は常にこの「image ビルド経由」を通る。つまり disk はこのアカウントでも本来効くはずで、単に `inspect_sandboxes` が `Resources(...)` を組み立てる際に `disk` を渡していないだけ、という最初の診断が正しかった。
3. **`vendor/inspect_sandboxes`(`git subtree`)に disk 対応を追加**:
   - `git subtree add --prefix=vendor/inspect_sandboxes <upstream> main` で `meridianlabs-ai/inspect_sandboxes` を丸ごと取り込み(履歴つき、ネストした `.git` は無し)。`_vendor/`(参照専用クローン群: inspect_harbor 等)とは区別し、実際に依存として使う vendor は `vendor/`(アンダースコアなし)に置く方針。
   - `pyproject.toml` の `[tool.uv.sources]` で `inspect-sandboxes` をこのローカルパスに editable 解決。
   - `vendor/inspect_sandboxes/pyproject.toml`: `[tool.hatch.version] source = "vcs"` は subtree 化で `.git` が無くなり動かないため、`path = "src/inspect_sandboxes/_version.py"` に変更し `_version.py` を `0.4.0+swallow` に固定(この変更は upstream PR には含めない)。
   - `daytona/_compose.py` の `create_single_service_params()` と `daytona/_dind_env.py` の同等箇所に `disk=resources_override.get("disk")` を追加(cpu/memory/gpu と同じパターン)。`docs/daytona.qmd` の該当テーブルと例も更新。
   - `apply_daytona_extensions()` 自体(`x-daytona.resources` から dict を読む側)は変更不要 — 既に任意のキーを持つ dict として渡ってくるので、消費する側(上記2箇所)を直すだけで足りた。
4. **`inspect_swallow` 側の変更**: `converters.py` の `harbor_to_compose_config()`/`harbor_task_to_sample()` に `disk_gb` を追加。`x-daytona.resources` は「丸ごと上書き」される仕様(部分マージではない)ため、disk を設定する際は compose service 側で計算済みの cpu/memory も一緒に詰め直して失われないようにしている(`_with_daytona_extensions()`)。disk サイズの算出(`storage_mb` からの安全率つき計算)は solver ではなく `task.py` の `_target_disk_gb()` としてタスク構築時に行うようにした(resize が不要になったので solver 自体が不要になった)。
   - `solvers.py` は削除(resize ベースの実装は動作しないため)。
5. **DinD(複数サービス)分岐は考慮不要と確認済み**: `~/.cache/harbor/tasks/packages/cais` にキャッシュ済みの 731 タスク全件を確認し、`docker-compose.yaml`/`compose.yaml` を持つものは 0 件。
6. **今後**: disk 対応を `meridianlabs-ai/inspect_sandboxes` 本家に upstream PR として提出する予定(`vendor/inspect_sandboxes` 側のバージョニング変更は含めず、`_compose.py`/`_dind_env.py`/docs の disk 対応のみを切り出す)。

## 実装フェーズ

### Phase 0: ブランチ作成 — 完了

`feature/swebench-pro-custom-task`

### Phase 1: `inspect_harbor` タスクの複製 — 完了

- `src/inspect_swallow/swebench_pro/` に以下を複製・移植した:
  - `task.py`(`inspect_harbor/_harbor/task.py` 相当。`cais_swebenchpro` 専用に package loading 経路のみへ簡素化。path/git-task/legacy-registry 経路は削除)
  - `converters.py`(`harbor_task_to_sample` 等。import パスのみ変更)
  - `scorer.py`(`harbor_scorer`。import パスのみ変更)
  - `sandbox_utils.py`(無変更)
- `pyproject.toml` に `harbor` を依存関係として追加(`inspect-harbor` は追加していない — `DEVELOPMENT_GUIDE.md` 準拠)。`uv sync` で `harbor==0.18.0` がインストールされた。
- `_registry.py` に `from inspect_swallow.swebench_pro import cais_swebenchpro` を追加。
- **動作確認済み**: `cais_swebenchpro(n_tasks=1)` を本パッケージとオリジナルの `inspect_harbor._tasks.cais_swebenchpro` の両方で実行し、同一タスク (`cais/instance_future-architect__vuls-edb324c3d9ec3b107bf947f00e38af99d05b3e16`) について sample id・input(1391文字)・metadata キー一覧・sandbox の ComposeConfig(イメージ名・build context・cpus・mem_limit)が完全一致することを確認した(`sandbox_env_name="docker"` で比較。デフォルトは本パッケージでは `"daytona"` に変更している)。
- 実際のサンドボックス実行(agent 実行・verifier 採点)はまだ検証していない — Phase 2 の disk 修正と合わせて確認する。

### Phase 2: Disk 問題の解決 — 実装完了(方式転換あり)、実機での完全なE2E検証は未実施

上の「解決策の変遷」の通り、最終的に **`vendor/inspect_sandboxes`(git subtree)に disk 対応を追加し、作成時に `x-daytona.resources.disk` として渡す**方式に落ち着いた。

- `pyproject.toml`: `harbor` に加え、`[tool.uv.sources]` で `inspect-sandboxes` を `vendor/inspect_sandboxes` の editable path に切り替え。
- `vendor/inspect_sandboxes/src/inspect_sandboxes/daytona/{_compose.py,_dind_env.py}`: `Resources(...)` 構築時に `disk=resources_override.get("disk")` を追加。`docs/daytona.qmd` も更新。
- `converters.py`: `harbor_to_compose_config()`/`harbor_task_to_sample()` に `override_storage_mb` を追加 — **`override_cpus`/`override_memory_mb`/`override_gpus` と完全に同じパターン**(`None` なら `env_config.storage_mb` をそのまま使い、指定があればそれで上書き)。`_with_daytona_extensions()` で `x-daytona.resources` に cpu/memory も一緒に詰め直す(上書きされて消えないように)。
- `task.py`: 独自の安全率・下限値ロジック(`_target_disk_gb()`, 2倍の safety multiplier, 20GB フロア)は**削除した**。cais/swebenchpro の 731 タスク全件で `storage_mb`(=10240)・`cpus`(=1)・`memory_mb`(=4096)・`gpus`(=0) が完全に同一であることを確認した上で、「disk 不足で teleport が落ちた」原因は disk 転送自体が壊れていたこと(常に3GiBだった)であって、宣言通りの10GBそのものが不足しているという証拠は無いと判断。cpu/memory/gpu と対称に、harbor の宣言値をそのまま尊重し、`override_storage_mb` を上書き用のエスケープハッチとして残すのみにした。10GBで実際に足りないと判明すれば `override_storage_mb` で上書きするか、task 側の `storage_mb` 宣言が過小という報告にする方が筋が通る。solver チェインは(resize が不要になったので)`react()` のみに戻した。
- ついでに **cpu/memory/gpu は既存の `override_cpus`/`override_memory_mb`/`override_gpus` で(Phase 1 の複製時点から)カスタマイズ可能**であることを確認した(追加実装不要)。
- **auto-stop-interval**: `x-daytona.auto_stop_interval` として書き込み。`cais_swebenchpro()` のデフォルトは 60分(`swallow-evaluation-agentic-private` の `enable_daytona_sandbox_auto_stop.py` が事後的に当てていたのと同じ値)。これにより同スクリプトのような事後クリーンアップ運用が本来不要になるはず。
- 静的検証: `cais_swebenchpro(n_tasks=1)` で `Sample.sandbox.config.extensions` に `x-daytona.resources == {"cpu": 1, "memory": 6, "disk": 10}` が正しく載ること(`override_storage_mb=30720` 指定時は `disk: 30` になること)を確認済み。`inspect_sandboxes.daytona._compose.create_single_service_params()`(実際に `sample_init()` が呼ぶ関数そのもの)に通しても同じ形の `Resources` になることを確認済み(`gravitational/teleport` インスタンスで検証)。
- **未検証**: 実際に Daytona 上で Dockerfile をビルドしてサンドボックスを作成し、`disk` が本当に反映されるか(コストのかかる実処理のため未実施)。同じ `create_single_service_params()` の出力形は、軽量イメージでの直接検証(`disk=10` 指定 → 実際に `disk=10`)で確認済みの形と一致するため、動作する可能性は高いと見ている。ユーザーの手動確認待ち。

### Phase 3: mini-SWE-agent 化 — 実装・検証まで完了したが**断念**、react (inspect_evals 仕様) へ移行

**最終結果 (2026-07-16)**: mini-swe-agent (inspect_swe) は撤去し、solver を
inspect_evals/swe_bench のデフォルト `swe_bench_agent_with_inspect_tool_support`
(react + python/bash_session/text_editor)の複製(`solvers.py`、複製元 commit 6ddf0254、
`compaction` パラメータのみ追加)に差し替えた。断念の理由:

- サードパーティ製 CLI を 731 種の雑多なイメージへ実行時インストールする方式は、イメージの
  多様性の数だけ地雷がある。実際に3連続で障害: (1) python3.11 が無いイメージで uv が
  GitHub(遮断済み)へフェッチ、(2) litellm のコスト計算がブリッジモデル名で必ず失敗、
  (3) Alpine (musl) イメージで wheel 解決不能 — inspect_swe が `--platform musllinux_1_1` を
  単一指定するが、fastuuid(1_1 の wheel のみ)と tiktoken>=0.8(1_2 のみ)が混在し原理的に
  解決不能(複数 `--platform` 指定で解決することはホストで検証済み、upstream 報告候補)。
  (3) の修正には inspect_swe のプライベートキャッシュへの事前充填ハックが必要と判明した時点で
  移行を決断。
- 対して react + inspect-sandbox-tools 方式は sandbox 内インストールが存在しない。
  bash_session/text_editor を支える `inspect-sandbox-tools` は自己完結 static バイナリで、
  ホストが S3 から取得し write_file で注入(musl 専用ビルドも公式に存在)。7/13 の react run
  では Alpine の teleport 含む全 20 タスクで動作実績あり。
- 比較可能性: cais 版は anti-exploitation 改変の時点で公開リーダーボードとの直接比較は
  既に不成立。本来の目的(複数モデルの同一スキャフォールド比較)は react で満たせる。
- mini-swe-agent 固有の修正(python3.11 prebuild 配線、`MSWEA_COST_TRACKING`)は revert
  (`a35ee0b`)。vendor の `x-daytona.prebuild_commands` 拡張と `converters.py` の
  `daytona_prebuild_commands` パラメータは汎用機能として残置。prebuild レイヤーが消えたことで
  digest は 7/13 時点に戻る(vuls-edb324c3 は汚染 digest に再度当たるが respin が自己回復)。
- `CompactionSummary` は維持(モデル間公平性の論拠は solver に依存しない)。

**移行後の検証状況**:

- オフライン構築確認済み: `cais_swebenchpro(n_tasks=1)` がサンプル 1 件・daytona sandbox・
  react solver で正しく構築される(2026-07-16)。
- PoC 済み(teleport / Alpine 1件、log `2026-07-15T17-10-47-...d39pXMQGgua5MxtCgVuSrR.eval`):
  Daytona + Alpine 上で `inspect-sandbox-tools` static バイナリの注入が成功し、
  bash_session 64 回(エラー 0)・text_editor 14 回(エラー 3 件はいずれも agent の
  old_str 不一致で、インフラ起因ではない)が正常動作。working time 22.7 分の時点で
  手動キャンセル(採点まで未到達だが、scorer は移行で無変更・7/13 run で実績あり)。
- 20 件 run 完走済み(log `2026-07-16T01-53-16-...6LELdJ9WjuuZ3mpenUcxGZ.eval`、status: success):
  6/20 解決。harness 起因の失敗ゼロ(sample error 0 件、bash_session/python のツールエラー 0 件。
  text_editor のエラーは全て agent の old_str 不一致等で、ツール実装起因ではない)。
  message_limit 300 は妥当(実測最大 205 メッセージ、打ち切りゼロ)。python ツールは
  20 件中 3 件でのみ使用(bash で代替されており想定通り)。

以下は断念までの実装記録(再発時・upstream 報告用に保持):

[`inspect_swe`](https://meridianlabs-ai.github.io/inspect_swe/) パッケージが Mini SWE Agent を公式にラップした solver を提供しているため、自前実装はせずこれを使う。

- `pyproject.toml` に `inspect-swe` を依存関係として追加。
- `task.py` の `solver=react(tools=[bash, python, update_plan], compaction=CompactionEdit())` を `solver=mini_swe_agent(compaction=CompactionSummary())` に置き換え。`bash`/`python`/`update_plan`/`react`/`CompactionEdit` の import は不要になり削除。
- **ネットワーク遮断との衝突が実際に発生し、対処した**: cais の task.toml は `allow_internet = true`(遮断は entrypoint.sh の GitHub 系ホストの `/etc/hosts` null-route のみ)で PyPI は通るが、`inspect_swe` のインストーラは `uv tool install --python 3.11`(バージョンは upstream にハードコード)を実行し、イメージに python3.11 が無いと uv が GitHub releases(python-build-standalone)から自動取得しようとして **Connection refused で必ず失敗**する。実際 20 件 run では python3.11 を同梱する ansible 系イメージだけエージェントが動き、他は全滅した(`inspect_swe` の `sandbox_exec` が stderr しか報告せず、真因は stdout に隠れていた)。
- 対処: `vendor/inspect_sandboxes` に汎用拡張 `x-daytona.prebuild_commands`(Dockerfile ビルドに RUN レイヤーを追記、`Image.run_commands` 経由)を追加し、`task.py` から python3.11 の焼き込みコマンド(`MINI_SWE_AGENT_PREBUILD_COMMANDS`)を渡す。GitHub 遮断は**実行時のみ**(entrypoint.sh のコメント通り Docker は build/run 間で /etc/hosts をリセットする)なので、ビルド時に uv(隔離した `/opt/inspect-swallow/` 配下、イメージ自前の uv 0.7.13 は温存)で python3.11 を取得し `/usr/local/bin/python3.11` に symlink — 「PATH に python3.11 がある」という ansible 系で実証済みの成功条件を全イメージで再現する。`command -v python3.11` ガード付きで冪等。
- 副次効果: prebuild レイヤーで全タスクの digest が変わるため、既知の汚染 digest(バグ2)からも自然に脱出。代償は変更後初回 run の全イメージ再ビルド(タスクあたり +1 分前後、以後はキャッシュ)。
- E2E 検証済み(最悪ケース = python3.11 なし・旧 digest 汚染ありの vuls タスク): ビルド 59 秒で成功 → `python3.11` が PATH で解決 → `uv tool install --python 3.11 mini-swe-agent==2.2.3` 成功 → `mini` バイナリ配置確認。
- **コスト計算エラーへの対処**: mini-swe-agent はモデル呼び出しごとに litellm で費用を計算し、価格表に無いモデルだと初回呼び出しで RuntimeError になる(`cost_tracking` のデフォルトが strict)。ブリッジ経由のモデル名は常に `openai/inspect`(価格表に無い)で、加えてセルフホストモデルの評価も予定しているため litellm 価格表には恒久的に頼れない。`mini_swe_agent(env={"MSWEA_COST_TRACKING": "ignore_errors"})` で無効化(mini-swe-agent 2.2.3 の `litellm_model.py:35` が環境変数を直接読むことをwheelで確認済み)。使用量は Inspect 側が記録するので失うものは無い。
- compaction 戦略の選定: Inspect AI 公式ドキュメント(`references/inspect_ai_compaction.md`)は `CompactionAuto`(native 対応モデルはネイティブ圧縮、非対応モデルは summary にフォールバック)を「ほとんどのユースケースで推奨されるデフォルト」としている。しかし本タスクは**複数モデルを比較するベンチマーク**であり、`CompactionAuto` はモデルのプロバイダによって圧縮メカニズム(native か summary か)が変わってしまい、スコア差がコーディング能力由来か圧縮方式由来か区別できなくなる公平性の問題がある。よって全モデル共通で `CompactionSummary()` に固定した(Edit/Trim は長い探索 trajectory で情報を失いやすいため不採用。ドキュメントも「Edit and trim compaction are good for short or medium horizon tasks」と位置づけている)。
- 動作確認: `cais_swebenchpro(n_tasks=1)` で Task 構築・solver 差し替えを確認済み。実際の sandbox 実行(mini-swe-agent 本体のダウンロード含む)による E2E は未実施 — 次回の eval 実行時に確認する。
- import・使い方(公式ドキュメント確認済み):
  ```python
  from inspect_swe import mini_swe_agent

  Task(
      dataset=samples,
      solver=mini_swe_agent(
          system_prompt="",        # 必要なら task.toml の instruction 等に合わせて調整
          model=None,              # 省略時は task の primary model を使用
          sandbox=None,            # 省略時は task の sandbox 設定を継承
          version="stable",        # "stable" | "latest" | "x.x.x" | "sandbox"
      ),
      scorer=harbor_scorer(),
  )
  ```
  主なパラメータ: `system_prompt`, `centaur`, `attempts`, `model`, `filter`, `retry_refusals`, `compaction`, `cwd`, `env`, `user`, `sandbox`, `version`。
- `mini_swe_agent()` は `sandbox_agent_bridge()` 経由でサンドボックス内で実行され、モデル API 呼び出しは Inspect 側にプロキシされる方式。`version="stable"` だと初回サンプルで mini-swe-agent 本体を `uv` 経由でダウンロード・インストールする(ネットワークアクセスが必要な点に注意 — cais 版のネットワーク遮断設定と衝突しないか要確認)。
- `react()` の `tools=[bash, python, update_plan]` や `compaction=CompactionEdit()` に相当する設定が必要か、`mini_swe_agent()` 側の対応する引数(`compaction` 等)で代替できるか確認する。

### Phase 4: その他バグ対応

- 実行中に見つかったバグをここに追記し、随時対応する。

#### 見つかったバグ

1. **`ensure_daytona_disk` が常に no-op していた(修正済み)**
   - 症状: 手動検証で `min_disk_gb` を指定してもサンドボックスのストレージが 3GiB(Daytona デフォルト)のまま変わらなかった。
   - 原因: `inspect_ai.util.sandbox()` は生の provider 環境ではなく `SandboxEnvironmentProxy` を返す。実体は private な `_sandbox` 属性の中にあり、`DaytonaSingleServiceEnvironment.sandbox`(生の daytona_sdk オブジェクト)はさらにその奥。`getattr(sandbox(), "sandbox", None)` は常に `None` を返し、`ensure_daytona_disk` は例外もログも出さず静かに何もしていなかった。
   - 修正: `sandbox().as_type(DaytonaSingleServiceEnvironment)` という public な unwrap API(`inspect_sandboxes` 自身が DinD 実装で使っているのと同じパターン)を使うように変更。対象外の型のときは `TypeError` を捕捉して no-op する。
   - 教訓: Daytona デフォルトのストレージは(当初「5GBくらい」と見積もっていたが)実際には **3GiB**。
   - 追記: この修正の後、`resize()` 自体が Daytona 側で 404(未提供)と判明し、resize ベースのアプローチごと `solvers.py` を削除した。「作成時に disk を渡す」方式(`vendor/inspect_sandboxes` への disk 対応追加)に切り替えている。詳細は「解決策の変遷」節を参照。

2. **Daytona の sandbox create が特定タスクで必ずハングする(修正済み: create リトライの respin 化)**
   - 症状: `cais/instance_future-architect__vuls-edb324c3...` の sandbox 作成が、ビルドログ最終ステップ `exporting to image` で毎回ハング(2026-07-14〜15 に5回連続再現)。15〜20分後にサーバー側 watchdog が ERROR 化。さらに既存のリトライ(`exec_retry`)は同じ params(=同じ名前)で再試行するため、CREATING のまま居座るゾンビと衝突して `DaytonaConflictError: already exists` で全滅していた。
   - 原因調査: 名前長(74文字)・イメージサイズ(1.42GB)・Dockerfile 内容は、成功する兄弟タスク(`vuls-407407d3...`、同じ名前長・1.39GB・構造同一の Dockerfile)との対照で全て棄却。7/13 には同タスクが正常起動していたことも eval ログで確認。対照実験で (a) 別タスクは 2.3 秒で起動(=Daytona はビルド済みイメージを digest キーでサーバー側キャッシュしている)、(b) 同一内容の Dockerfile に no-op レイヤーを 1 行足して digest を変えると 64.6 秒で正常ビルド、を確認。→ **結論: 7/14 の一時障害時に、この Dockerfile の digest にキーされたサーバー側ビルド状態が汚染され、以降同じ digest のビルドが決定論的に同じ汚染に当たっていた**(タスク固有の問題ではない)。
   - 修正: `vendor/inspect_sandboxes` の `create_sandbox()`(`daytona/_sandbox_utils.py`)を respin 型リトライに変更 — 失敗時に (1) ゾンビ sandbox を best-effort 削除、(2) 名前の hex サフィックスを再生成(Conflict 回避)、(3) Dockerfile ビルドの場合は `Image.run_commands()` で no-op レイヤーを追加して digest を変更、してから再試行(最大3回)。実機の汚染 Dockerfile での E2E 検証済み: attempt 1 タイムアウト → respin → attempt 2 が 72 秒で成功。
   - 備考: 通常時は digest 無改変なのでサーバー側キャッシュ(2〜3秒起動)をフル活用できる。汚染 digest はサーバー側に残るため、汚染が解消されるまで各 run の最初の 1 attempt 分(create timeout まで)は待たされてから自己回復する(最大2 attempt で有界)。これも無くす「respin 結果のローカル永続化」は実装したうえで**却下・破棄した** — 評価の作業担当者は複数人・複数マシンで、Daytona 組織だけが共有されるため、マシンローカルのキャッシュは自分の環境しか治さず解決策にならない。共有状態なしの現設計を最終形とする。名前 respin + ゾンビ掃除の部分は upstream PR 候補。Daytona サポートには 7/14 に報告済み(7/15 に digest キー汚染の切り分け結果を続報済み)。
   - 追補(ゾンビ回収): create 失敗が残すゾンビ sandbox は CREATING の間(サーバー側 watchdog が ERROR にするまで 15〜20分)削除できず、既存の task_cleanup の孤児掃除は delete 1回失敗で諦めるため ERROR のまま残留していた(自動削除はされない — 手動削除で消えていたことを確認)。対策として失敗 attempt の名前をレジストリに記録し、task_cleanup で `reap_zombie_sandboxes()`(存在確認 → 404なら完了 / delete 成功まで 30秒間隔で再試行、上限25分)が確実に回収する。実機E2E検証済み: ゾンビ生成 → CREATING 中は削除失敗(26回)→ ERROR 遷移後に削除成功、組織内残留ゼロ。

### Phase 5: ドキュメント整備

- `DEVELOPMENT_GUIDE.md` の規約に従い、`README.md`(差分・カスタマイズ項目・デフォルト設定・動作検証結果)と `eval.yaml` を作成する。
- 本 `PLAN.md` は実装が安定した時点で `README.md` の「Difference from default implementation」節に要約を反映し、役目を終えたら削除してよい。

## オープンな論点

- (解決済み)`min_disk_gb` の動的算出 vs 固定値 → cais/swebenchpro 全731タスクの `storage_mb`/`cpus`/`memory_mb`/`gpus` が完全に同一(バラつき無し)と判明したため、独自の安全率ロジックは不要と判断し削除。`override_storage_mb` で cpu/memory/gpu と対称なシンプルな上書きのみにした。
- `inspect_sandboxes` の `x-daytona.resources` を「丸ごと置き換え」ではなく「部分マージ」にする修正(`_with_daytona_extensions()` の簡略化につながる、cpu/memory を disk と一緒に詰め直す必要がなくなる)は今後の TODO。upstream にも出す価値がある独立した bug fix。

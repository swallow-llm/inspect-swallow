# `_harbor/`

Harbor 形式のタスクを Inspect AI で動かすための共通モジュール．SWE-bench Pro と DeepSWE が使う．

## 複製元

inspect_harbor v1.0.0（commit `a628d1b`，MIT，[LICENSE](LICENSE)）の `_harbor` を複製した．
[DEVELOPMENT_GUIDE.md](../../../DEVELOPMENT_GUIDE.md) の方針により，inspect-harbor と `harbor` は依存に追加しない．

## 複製元との相違点

### 削ったもの

- タスクの取得元は Harbor Hub だけ（ローカルパス，git，旧 registry は削除）
- 複数ステップ，Windows コンテナ，`trajectory.json` つき，agent と verifier でネットワーク指定が切り替わるタスクは，読み込み時にエラー
- `mcp_servers`，`skills_dir`，`allowlist` は警告のみで反映しない

### 追加・変更したもの

- `converters.py`: `compose_extensions`，Daytona の disk / timeout の転送，ネットワーク指定の実効値が agent と verifier で異なればエラー
- `scorer.py`: `patch_filter`，`verifier_script_transform`，`verifier_env_transform`，`raise_on_negative_reward`，`VerifierRunOptions`（Daytona 向けの実行オプション），`compare_unmodified`（一時機能）を追加．既定では無効

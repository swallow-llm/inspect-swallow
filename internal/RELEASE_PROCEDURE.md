# inspect-swallow リリース手順メモ

> [!NOTE]
> このファイルは公開版に含めないこと．

## 前提

| 名前 | 内容 |
|---|---|
| remote `origin` | 非公開リポジトリ `swallow-llm/inspect-swallow-private` |
| remote `public` | 公開リポジトリ `swallow-llm/inspect-swallow` |
| ブランチ `main` | 開発用．内部向けファイルを含む |
| ブランチ `release` | 公開用．`public/main` と一致させる |
| バージョン名 | `vX.Y.Z`．`pyproject.toml` の `version` と一致させる |

main の履歴は release にそのまま引き継ぐ（squash する必要はない）．したがって，release で取り除いたファイルも公開リポジトリの履歴には残る．

main と release の違いは次の2つだけにする．それ以外の修正は main で行い，release に取り込む．

| 違い | 対象 |
|---|---|
| release で取り除く | `debug/`，`references/`，`internal/` |
| release だけに置く | `inspect-ai-patches/`，`task_settings/benchmarks/` |

release だけに置くものの原本は [swallow-evaluation-agentic-private](https://github.com/swallow-llm/swallow-evaluation-agentic-private) にある．修正するときは原本を直す．README は同梱を前提に書いてあるので，main ではこれらへのリンクが切れている．

* `inspect-ai-patches/`：`pyproject.toml` の依存関係には追加しない．
* `task_settings/benchmarks/`：`inspect_swallow/*` のタスクの設定だけを同梱する．BFCL と SWE-bench Verified の設定は，依存関係に含まれない inspect-evals が必要なので除く．

## 初回のみ

本リポジトリの直下で実行する．main の作業フォルダに影響を与えないように，release の作業は別の worktree で行う．

```bash
git remote add public https://github.com/swallow-llm/inspect-swallow.git
git switch main && git pull
git worktree add -b release ../inspect-swallow-release main
```

## 事前準備

main で以下を済ませて push しておく．

* README，CONTRIBUTORS，各ベンチマークの README の更新
* `pyproject.toml` の `version` の更新と `uv lock`
* テスト：`uv run --locked pytest`
* 履歴に API キーが含まれていないことの確認．履歴ごと公開されるので，見つかった場合は公開前にキーを無効化する

リリース本文は `_release/release_notes_vX.Y.Z.md` に置く（git の管理対象外）．ベンチマークの追加，仕様変更，バグ修正を書く．スコアに影響する変更は，影響の大きさも書く．

## リリースの作成

### 1. main を release に取り込む

```bash
cd ../inspect-swallow-release
git fetch origin
git merge --no-commit --no-ff origin/main
```

初回は `Already up to date.` と表示されるが，そのまま進めてよい．
2回目以降，取り除いたファイルが main で更新されていると `CONFLICT (modify/delete)` になるが，この衝突は手順2で解消される．それ以外の衝突は手で解消する．

### 2. 内部向けファイルを取り除く

```bash
git rm -rfq --ignore-unmatch debug references internal
```

### 3. inspect-ai-patches とベンチマーク設定を同梱する

```bash
TMP=$(mktemp -d)
git clone --depth 1 https://github.com/swallow-llm/swallow-evaluation-agentic-private.git "$TMP/agentic"
rm -rf inspect-ai-patches task_settings
cp -r "$TMP/agentic/inspect-ai-patches" .
mkdir -p task_settings/benchmarks
grep -lE '^ *task: *inspect_swallow/' "$TMP"/agentic/task_settings/benchmarks/*.yaml | xargs cp -t task_settings/benchmarks
git add -A inspect-ai-patches task_settings
git -C "$TMP/agentic" rev-parse --short HEAD   # コミットメッセージに記録する
```

### 4. 確認してコミットする

```bash
git status --short
git diff --cached --stat origin/main   # main との違いが「前提」の表のとおりか確認する

env -u VIRTUAL_ENV uv sync --locked
env -u VIRTUAL_ENV uv pip install ./inspect-ai-patches
rm -rf inspect-ai-patches/build   # インストール時にできる中間ファイル
env -u VIRTUAL_ENV uv run --locked inspect list tasks src/inspect_swallow
grep -h expected_version task_settings/benchmarks/*.yaml   # 各ベンチマークの eval.yaml の version と一致するか確認する

git commit -m "release: vX.Y.Z (swallow-evaluation-agentic: <手順3のコミット>)"
```

### 5. 非公開リポジトリでタグと Release を作って確認する

```bash
git push -u origin release
git tag -a vX.Y.Z -m "Release vX.Y.Z"
git push origin vX.Y.Z

NOTES=../inspect-swallow-private/_release/release_notes_vX.Y.Z.md
gh release create vX.Y.Z -R swallow-llm/inspect-swallow-private --title vX.Y.Z --notes-file "$NOTES"
```

### 6. 公開リポジトリに反映する

リリース本文は，手順5のあとに GitHub 上で直した場合に備えて，非公開リポジトリから取り直す．

```bash
git push public release:main
git push public vX.Y.Z
gh release view vX.Y.Z -R swallow-llm/inspect-swallow-private --json body -q .body > "$NOTES"
gh release create vX.Y.Z -R swallow-llm/inspect-swallow --title vX.Y.Z --notes-file "$NOTES"
```

公開後，README のリンクが切れていないことを公開リポジトリ上で確認する．

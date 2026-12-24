# inspect-ai-patches

**OpenRouter や vLLM を用いた評価** のために Inspect AI を補正する Inspect AI 拡張パッケージ．機能1 は OpenRouter 以外にはなにも影響しない．機能2 は vLLM を用いた評価にだけ影響する．機能3 は vLLM と OpenRouter を用いた評価にだけ影響する．

本パッケージは Inspect Eval の実行時に自動的にロードされる．CLI `inspect eval` および SDK `import inspect_ai` のいずれでも機能する．提供する機能は以下の通り．

1. [モデル情報（コンテキスト長）の登録](#1-モデル情報の登録)
2. [vLLM のコンテキスト長をコンテキスト圧縮に反映させる修正](#2-vllm-のコンテキスト長をコンテキスト圧縮に反映させる修正)
3. [ツール呼び出しの Strict Mode を無効化](#3-ツール呼び出しの-strict-mode-を無効化)

Inspect AI のアップデートでパッチの適用に失敗した場合の挙動は[パッチの適用に失敗した場合](#パッチの適用に失敗した場合)を参照．

## 1. モデル情報の登録

### なぜ必要か

Inspect AI は，コンテキスト長などのモデル情報を使う（たとえばコンテキスト圧縮）ために内部DBを持っているのだが，OpenRouter 経由のモデルは内部DBに網羅されていない．
未登録のモデルを評価すると `Unable to determine context window for openrouter/...` という警告が出て，既定値（128k）でコンテキスト圧縮などが動いてしまう．

### しくみ

`inspect_ai_patches/model_info.json` に OpenRouter のモデル情報を保存している．

```json
{
  ...
  "qwen/qwen3-32b": {"context_length": 131072},
  ...
}
```

### モデル情報の更新

Inspect AI コンソールに `Unable to determine context window for openrouter/...` という警告が出ている場合はモデル情報が漏れているのでモデル情報を更新してください．  
仮に `.env` に OpenRouter API Key が入ってるとして，モデル情報を更新するコマンドは以下の通りです．

```sh
source .env 

curl -sf https://openrouter.ai/api/v1/models \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
| jq -S '[.data[]
          | select(.context_length != null)
          | {key: .id, value: {context_length: .context_length}}] | from_entries' \
> inspect_ai_patches/model_info.json
```

## 2. vLLM のコンテキスト長をコンテキスト圧縮に反映させる修正

### なぜ必要か

Inspect AI の vLLM provider は，サーバの `/v1/models` が返す `max_model_len` をコンテキスト長として登録する（[inspect_ai PR #4216](https://github.com/UKGovernmentBEIS/inspect_ai/pull/4216)）．ただし登録するタイミングは最初の応答生成時である．
一方で，コンテキスト圧縮（compaction）は，設問初期化時にトリガのしきい値が設定される．
このため，最初に解く設問（N並列で解く場合は最初のN問）だけは，compaction のしきい値がカタログの値になってしまう．カタログにないモデルはデフォルト値の 128k になってしまう（inspect-ai 0.3.261 で確認）．

### しくみ

`inspect_ai_patches/vllm_context_window.py` が，task 初期化時の hook でコンテキスト長を登録する．登録処理そのものは Inspect AI の実装を呼ぶだけなので，要するに `max_model_len` を登録するタイミングを早めるだけである．これで，最初に解く設問にも正しい compaction が行われる．

`--log-level info` で `vLLM server reports max_model_len=...` が設問の開始前に表示されていれば，正しく機能している．

もしも Inspect AI 公式が修正した場合は `inspect_ai_patches/__init__.py` の `apply("vllm_context_window", ...)` の行を削除すること．

## 3. ツール呼び出しの Strict Mode を無効化

### なぜ必要か

Inspect AI は vLLM と OpenRouter へのリクエストでツール呼び出しに `strict: true` を付けて Strict Mode の有効化をサーバ側に要求する．このとき vLLM は，制約付きデコーディングを用いて，ツール定義に準拠したツール呼び出しの生成を行う．つまり，存在しないツール名や引数を含む呼び出しが生成されないようにする．参考：[Constrained Decoding Behaviour](https://docs.vllm.ai/en/latest/features/tool_calling/#constrained-decoding-behavior)

Strict Mode はツール呼び出しエラーを減らして動作が安定する一方で，一律に有効化することには以下のような問題がある．  
1. Strict Mode の使用可否がモデル系列により異なる．たとえば Gemma 4 や Inkling は使えない．また gpt-oss のように vLLM のアップデートで対応することもある．このため評価条件を揃えられなくなる
2. 一部のモデルは引数の順序も強制するため，任意で付ける引数が誤って無視される場合がある．たとえば 任意引数 `foo, bar` に対してモデルがまず `bar="a"` を生成すると `foo` は生成できなくなる．これによってスコアが不当に低下する
3. エージェントモデルの研究開発において重要である，ツール呼び出しエラーに対するリカバリの挙動が観察できなくなる

**評価条件をそろえるため，ツール呼び出しはモデルに自由に書かせることにして，Strict Mode は原則として使用しない．**  
サーバー側で強制される場合は例外的に許容する．

### しくみ

`inspect_ai_patches/strict_tools.py` が vLLM と OpenRouter の `tools_to_openai` を差し替えて `strict: false` を付ける．
評価ログで `tools[].function.strict` が `false` になっていれば，正しく機能している．

## パッチの適用に失敗した場合

パッチは Inspect AI の private な関数・メソッドを差し替えたり呼び出したりしているので，Inspect AI のアップデートで適用できなくなることがある．その場合の挙動は以下の通り（`inspect_ai_patches/_guard.py`）．

1. 失敗したパッチごとにエラーを出す．残りのパッチの適用は続ける．
2. 評価を開始せず Inspect AI を停止させる．
3. 万一停止できなかった場合も，サンプルの開始ごとに警告を出し続ける．

エラーメッセージに失敗したパッチ名と理由が出るので，おそらく変化したであろう Inspect AI の実装に合わせてパッチを修正すること．不要になっていた場合はパッチを削除すること．

## 撤去したパッチ

- Anthropic API のプロンプトキャッシュ修正（`openrouter_cache_control`）：OpenRouter 経由の Anthropic モデルで会話履歴にキャッシュが効かない不具合を修正していた．Inspect AI 0.3.292 で公式に修正されたので撤去した．

以上

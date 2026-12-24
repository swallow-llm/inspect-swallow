# Inspect Swallow

Inspect Swallow は，評価フレームワーク [Inspect AI](https://inspect.aisi.org.uk/) の拡張パッケージです．[Swallowプロジェクト](https://swallow-llm.github.io/)が実装または改変した，エージェント型タスクのベンチマークを提供します．[Swallow LLM Leaderboard v2](https://swallow-llm.github.io/swallow-leaderboard-v2.ja.html) におけるエージェント型タスクの評価にも，本パッケージを使用しています．

Inspect AI は，モデルの呼び出し，ツールやサンドボックスの実行，採点，ログの記録を担います．本パッケージをインストールすると，`inspect eval` コマンドで評価できるベンチマークに `inspect_swallow/*` が追加されます．

## ベンチマーク

評価設定や実行方法は，各ベンチマークの README を参照してください．

| 分類 | ベンチマーク | タスクID |
| -- | -- | -- |
| ソフトウェア開発 | [SWE-Bench Pro](./src/inspect_swallow/swebench_pro/) | `inspect_swallow/cais_swebenchpro` |
| ソフトウェア開発 | [DeepSWE v1.1](./src/inspect_swallow/deep_swe/) | `inspect_swallow/deepswe_v1_1` |
| 情報探索 | [BrowseComp](./src/inspect_swallow/browse_comp/) | `inspect_swallow/browse_comp` |
| 質問応答 | [SimpleQA Verified](./src/inspect_swallow/simpleqa_verified/) | `inspect_swallow/simpleqa_verified` |
| 質問応答（日本語） | [Japanese SimpleQA](./src/inspect_swallow/japanese_simpleqa/) | `inspect_swallow/japanese_simpleqa` |
| 問い合わせ応対 | [tau2-bench](./src/inspect_swallow/tau2/) | `inspect_swallow/tau2_{airline,retail,telecom}` |
| 問い合わせ応対（日本語） | [J-tau](./src/inspect_swallow/j_tau/) | `inspect_swallow/j_tau_{airline,retail,telecom}` |
| バックオフィス業務 | [EnterpriseOps-Gym v1.1](./src/inspect_swallow/enterpriseops_gym/) | `inspect_swallow/enterpriseops_gym_v1_1` |
| マルチターン指示追従（日本語） | [J-MultiChallenge](./src/inspect_swallow/j_multichallenge/) | `inspect_swallow/j_multichallenge` |

## 環境構築

[uv](https://docs.astral.sh/uv/) を使用します．

```sh
git clone https://github.com/swallow-llm/inspect-swallow.git
cd inspect-swallow
uv sync --locked
```

動作確認は `uv.lock` に記録したバージョンで行っています．依存パッケージを更新した場合や，別の環境に本パッケージを追加した場合の動作は確認しておりません．

## 実行方法

API で提供されているモデルを評価する例です．API キーは環境変数または `.env` ファイルで設定します．

```sh
export OPENAI_API_KEY=...

uv run --locked inspect eval inspect_swallow/japanese_simpleqa \
  -T with_browsing=false \
  --model openai/gpt-5.5 \
  --model-role grader=openai/gpt-5.4-mini \
  --limit 5
```

vLLM などでホスティングしたモデルは，接続先を `VLLM_BASE_URL` で指定します．ツールを使うベンチマークでは，vLLM の起動時に tool call parser を指定してください．推論型モデルの場合は reasoning parser も指定してください．

```sh
export VLLM_BASE_URL=http://localhost:8000/v1

uv run --locked inspect eval inspect_swallow/japanese_simpleqa \
  -T with_browsing=false \
  --model vllm/Qwen/Qwen3.5-4B \
  --model-role grader=openai/gpt-5.4-mini \
  --limit 5
```

プロジェクト内部で使用しているベンチマーク設定は [task_settings/benchmarks](./task_settings/benchmarks/) にあります．Swallowリーダーボードと同一の設定であることは保証しかねますが，実行の参考にしてください．
ベンチマーク設定を使用するには `--run-config` で指定してください．

```sh
uv run --locked inspect eval \
  --run-config task_settings/benchmarks/japanese_simpleqa_v202611.yaml \
  --model openai/gpt-5.5
```

その他の使い方は [Inspect AI の公式ドキュメント](https://inspect.aisi.org.uk/)を参照してください．

### 外部サービス

Swallowプロジェクトでは，Web検索に [Tavily](https://tavily.com/)，サンドボックスに [Daytona](https://www.daytona.io/) を使用しています．このため推奨設定や動作確認はこの2つが中心ですが，どちらも必須ではなく，以下のように変更できます．

* サンドボックス：`--sandbox` で Docker，E2B，Modal などを指定します．参考：[Sandboxing](https://inspect.aisi.org.uk/sandboxing.html)
* Web検索：対応しているタスクの `search_providers` 引数で Exa，Google，またはモデル提供元の検索機能を指定します．これらは [Inspect AI](https://inspect.aisi.org.uk/tools-standard.html#sec-web-search) が提供する検索ツールです．本パッケージでは Tavily に適合した検索ツールを独自に実装して提供しています．

### inspect-ai-patches

vLLM または OpenRouter を使う評価のために，Inspect AI の挙動を補正する拡張です．インストールは任意です．コンテキスト長を正しく認識させ，ツール呼び出しの Strict Mode を無効にします．リーダーボードと条件を揃える場合はインストールしてください．詳細は [README](./inspect-ai-patches/README.md) を参照してください．

```sh
uv pip install ./inspect-ai-patches
```

## 開発

ベンチマークを追加する場合は，`src/inspect_swallow` 配下に実装して `_registry.py` に登録します．

開発者の一覧は [CONTRIBUTORS](./CONTRIBUTORS.md) を参照してください．

## ライセンス

本パッケージは MIT License で配布します．第三者に由来するコードおよびデータには，それぞれのライセンスが適用されます．詳細は [LICENSE](./LICENSE) を参照してください．

## 謝辞

本成果物 Inspect Swallow は、経済産業省と国立研究開発法人新エネルギー・産業技術総合開発機構 (NEDO) が推進するプロジェクト、AIロボット・フィジカルAIを見据えたマルチモーダル基盤モデル開発事業（FRONTia）のもと、産業技術総合研究所と東京科学大学が実施したものです。また、産総研政策予算プロジェクト「フィジカル領域の生成AI基盤モデルに関する研究開発」、文部科学省の補助事業「生成AIモデルの透明性・信頼性の確保に向けた研究開発拠点形成」、その他の支援を受けました。
また、産総研及びAIST Solutionsが提供するABCI 3.0を「ABCI 3.0開発加速利用」の支援を受けて利用しました。さらに、東京科学大学のスーパーコンピュータTSUBAME4.0を利用しました。

## 引用

```bibtex
@misc{inspect-swallow,
  author       = {{Swallow LLM Team} and Mizuki, Sakae and Saito, Koshiro and Matsushita, Naoya and Miyamoto, Sora and Nguyen, Tien Dung and Hiratsuka, Takaya and Kumdee, Thanasan and Zhou, Chuyan},
  title        = {Inspect Swallow},
  howpublished = {\url{https://github.com/swallow-llm/inspect-swallow}},
  url          = {https://github.com/swallow-llm/inspect-swallow},
  year         = {2026}
}
```

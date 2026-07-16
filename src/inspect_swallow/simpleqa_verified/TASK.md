# SimpleQA Verified Web検索対応版

## 要件

区分：推奨
実装：要実装．Inspect Evals の既存実装を拡張して Inspect Swallow に実装．

概要および評価設定

BrowseComp Web検索改良版と同一のWeb検索ツールを使用する．

* Inspect Swallow タスクID：inspect_swallow/simpleqa_verified
* タスク詳細：README.md を書いてください
* Web検索ツール：BrowseComp Web検索改良版 で実装したtoolを流用する．
    * web_search: tavily search API はAIによる回答を無効にする．OpenAI API内蔵のWeb検索ツールは使用しない．
    * web_browse: tavily extract API ベースのtoolのみを使う．response format を text にする．extract depth を advanced にする．
* Sandbox：不要
* メッセージ数上限：50
* 正誤判定モデル：GPT-5.4-mini 推論medium
* データセット：https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified
* ライセンス：MIT
* 設問数：1,000問
* 評価尺度：F1 score using LLM-as-a-Judge [Wei+, arXiv24]
* 集計カテゴリ：なし

## 検証

gpt-oss-120b (推論medium) および Claude Sonnet 4.5 (推論on) を用いて，Web検索ツールの有無および違いによるスコアを比較する．

* Web検索off（=オリジナル版の仕様）
* Web検索on，Tavily search AI回答あり，web_browse なし
* Web検索on，Tavily search AI回答なし，tavily extract あり

## 作業内容

### 現在の実装状況

現時点では，非Web検索版の最小実装まで完了している．

* `inspect_swallow/simpleqa_verified` としてタスクを登録済み．
* Google公式のSimpleQA Verifiedデータセット（1,000問）を固定リビジョンから読み込める．
* `problem` を入力，`answer` を正解としてInspectのSampleに変換できる．
* 通常の `generate()` による回答と，LLM-as-a-Judgeによる採点が動作する．
* モックモデルを用いた1サンプルの評価が完走することを確認済み．
* `with_browsing=True` でSimpleQA Verified専用Web検索agentを使用できる．
* Web検索のデフォルトはTavily Search（AI回答なし）およびTavily Extract（advanced，text）である．
* OpenAI内蔵検索およびChromium版web browserは使用しない．
* Sandboxなし，メッセージ数上限50をTaskへ設定済み．
* Web検索off，search-only，search + extractの3条件をタスク引数で指定できる．
* Webツール設定およびデフォルトoffを検証する回帰テストを追加済み．
* structured tool scorerをSimpleQA方式の辞書ScoreおよびF1 scoreへ接続済み．
* デフォルトgraderをGPT-5.4-mini（推論medium）として設定済み．
* grader modelおよびGenerateConfigは `scorer_model` で上書きできる．
* データセットrevisionを完全なcommit SHAで固定済み．
* grader，F1 score，Task設定を検証する自動テストを追加済み．
* READMEに設定，実行方法，採点方法および検証計画を記載済み．

以下は実モデルおよび外部APIを用いる検証作業として残っている．

* 実モデルを用いたWeb検索スモークテスト．
* gpt-oss-120bおよびClaude Sonnet 4.5による6条件の本評価．
* 本評価結果のREADMEへの追記．

### 実装方針および作業順序

#### 1. 非Web検索版をテストで固定する

Web検索機能を追加する前に，現在の非Web検索版を回帰テストで固定する．

* タスクをimportできること．
* Inspectのregistryに `simpleqa_verified` が表示されること．
* データセットが1,000問であること．
* `problem`，`answer`，metadataが正しくSampleへ変換されること．
* Sandboxが設定されていないこと．
* タスクversionおよびmetadataが正しいこと．
* データセットrevisionを短縮SHAではなく完全なcommit SHAで固定すること．

ここまでを非Web検索版の基準点とする．

#### 2. 採点処理とF1 scoreを確定する

Web検索の比較評価を始める前に，すべての条件で共通して使用する採点処理を確定する．

graderは各回答を次のいずれかに分類する．

* `CORRECT`
* `INCORRECT`
* `NOT_ATTEMPTED`

structured tool scorerを使用する場合も，最終的なScoreは次の形式へ正規化する．

```python
{
    "correct": 1.0,
    "incorrect": 0.0,
    "not_attempted": 0.0,
}
```

このScoreから次の値を集計する．

* `correct`
* `incorrect`
* `not_attempted`
* `attempted`
* `correct_given_attempted`
* `f_score`

主評価尺度は，SimpleQAと同様に次の調和平均とする．

```text
f_score = harmonic_mean(correct, correct_given_attempted)
```

topicやanswer typeごとのカテゴリ別集計は追加しない．

#### 3. 正誤判定モデルを設定する

デフォルトの正誤判定モデルを次のように設定する．

```text
model: openai/gpt-5.4-mini
reasoning_effort: medium
```

一方で，テスト，デバッグ，将来の再評価のために，タスク引数 `scorer_model` でモデルおよびGenerateConfigを上書きできるようにする．

#### 4. Web検索の有無を切り替えられるインターフェースを追加する

非Web検索版との比較を可能にするため，少なくとも次のタスク引数を設ける．

```python
simpleqa_verified(
    with_browsing: bool = False,
    search_providers=...,
    browsing_providers=...,
    scorer_model=...,
)
```

`with_browsing=False` の場合はツールを使用せず，通常の `generate()` で回答する．

`with_browsing=True` の場合はSimpleQA Verified専用のWeb検索agentを使用する．

#### 5. BrowseCompと同じWebツールを組み込む

BrowseCompのsolver全体ではなく，Inspect Swallowに実装済みのWebツールとprovider設定方式を流用する．BrowseComp固有のExplanation，Exact Answer，Confidence形式はSimpleQA Verifiedでは使用しない．

本タスクのデフォルトWeb検索設定は次のとおりとする．

```python
search_providers = {
    "tavily": {
        "include_answer": False,
    }
}

browsing_providers = {
    "tavily": {
        "format": "text",
        "extract_depth": "advanced",
    },
    "web_browser": False,
}
```

制約は次のとおりである．

* OpenAI API内蔵のWeb検索providerを使用しない．
* Tavily Search APIのAI生成回答を無効にする．
* 検索結果からページ本文を読む場合は `tavily_extract` を使用する．
* Chromiumベースの `web_browser` は使用しない．
* Sandboxは設定しない．

TASK.md中の `web_browse` はWebページ閲覧機能を指し，実際のInspect tool名は `tavily_extract` とする．

#### 6. SimpleQA Verified専用のWeb検索agentを実装する

Web検索agentには次の方針を指示する．

* `web_search` を用いて関連ページを検索する．
* 検索結果のsnippetだけでは不十分な場合に `tavily_extract` で本文を確認する．
* 必要に応じて複数ソースで事実を確認する．
* 最終回答は質問に対する簡潔かつ直接的な回答とする．
* BrowseCompのConfidence形式は要求しない．

長いページの取得によるcontext overflowが確認された場合は，BrowseCompと同様の `CompactionEdit` を使用する．

#### 7. Taskの実行制約を設定する

Web検索の有無にかかわらず，Taskへ次の設定を行う．

```python
Task(
    ...,
    sandbox=None,
    message_limit=50,
)
```

#### 8. 比較評価用の3条件を再現可能にする

##### A. Web検索off

```text
with_browsing=false
```

ツールを使用しないオリジナル版相当の条件とする．

##### B. Tavily SearchのAI回答あり，Webページ閲覧なし

```python
with_browsing = True
search_providers = {
    "tavily": {
        "include_answer": True,
    }
}
browsing_providers = {
    "tavily": False,
    "web_browser": False,
}
```

この条件は比較実験用のablationであり，本番のデフォルト設定にはしない．

##### C. Tavily SearchのAI回答なし，Tavily Extractあり

```python
with_browsing = True
search_providers = {
    "tavily": {
        "include_answer": False,
    }
}
browsing_providers = {
    "tavily": {
        "format": "text",
        "extract_depth": "advanced",
    },
    "web_browser": False,
}
```

この条件をWeb検索対応版の推奨設定とする．

### テスト計画

#### 単体テスト

* Web検索offではWebツールが設定されないこと．
* Web検索onでは `web_search` と `tavily_extract` のみが設定されること．
* デフォルトのsearch providerにOpenAIが含まれないこと．
* Tavily Searchの `include_answer` が `False` であること．
* Tavily Extractの `format` が `text` であること．
* Tavily Extractの `extract_depth` が `advanced` であること．
* Chromium版 `web_browser` が無効であること．
* Sandboxが設定されないこと．
* `message_limit` が50であること．
* デフォルトgraderがGPT-5.4-mini，推論mediumであること．
* CORRECT，INCORRECT，NOT_ATTEMPTEDの組合せからF1が正しく計算されること．
* topic等によるカテゴリ別metricが作られないこと．

単体テストではTavily APIを実際には呼び出さず，toolおよびprovider設定を検証する．

#### スモークテスト

評価は次の順に段階的に実行する．

1. モックモデルを用いたWeb検索offの1サンプル評価．
2. 実モデルを用いたWeb検索offの1サンプル評価．
3. 実モデルを用いたWeb検索onの1サンプル評価．
4. 各比較条件で10サンプル評価．
5. 問題がなければ各比較条件で100サンプル評価．
6. 最後に1,000問の本評価．

Web検索onのスモークテストでは次を確認する．

* Tavily SearchおよびTavily Extractが意図どおり呼ばれていること．
* OpenAI内蔵検索およびChromium版web browserが呼ばれていないこと．
* 50メッセージ以内で終了すること．
* 最終回答が簡潔でgraderによる採点が可能であること．
* graderのstructured tool callが安定して成功すること．

### 本評価計画

対象モデルは次の2つとする．

* gpt-oss-120b（推論medium）
* Claude Sonnet 4.5（推論on）

各モデルを3種類のWeb検索条件で評価するため，合計6評価を行う．

```text
2 models x 3 browsing conditions x 1,000 questions
```

すべての条件で次を固定する．

* データセットおよびrevision．
* 正誤判定モデルと推論設定．
* F1 scoreの計算方法．
* メッセージ数上限．
* 回答モデルの生成設定．
* Inspect Swallowのtask version．

評価結果には少なくとも次を記録する．

| 回答モデル | Web検索条件 | F1 | Correct | Attempted | Correct given attempted |
|---|---|---:|---:|---:|---:|
| gpt-oss-120b | off | TBD | TBD | TBD | TBD |
| gpt-oss-120b | Tavily answerあり | TBD | TBD | TBD | TBD |
| gpt-oss-120b | Tavily answerなし + Extract | TBD | TBD | TBD | TBD |
| Claude Sonnet 4.5 | off | TBD | TBD | TBD | TBD |
| Claude Sonnet 4.5 | Tavily answerあり | TBD | TBD | TBD | TBD |
| Claude Sonnet 4.5 | Tavily answerなし + Extract | TBD | TBD | TBD | TBD |

### READMEに記載する内容

実装とスモークテストの完了後に，実際に確認した設定およびコマンドをREADMEへ反映する．

* ベンチマーク概要．
* Inspect Evals版との差分．
* Web検索ツールの構成とデフォルト値．
* 必要なAPIキー．
* Web検索onおよびoffの実行方法．
* 3種類の比較条件の指定方法．
* graderおよびF1 scoreの説明．
* データセット，設問数，ライセンス．
* Sandbox不要およびメッセージ数上限．
* 検証結果．
* 既知の制約および注意事項．

### 推奨コミット単位

作業履歴を追跡しやすくするため，次の単位に分けてコミットする．

1. 非Web検索版の依存修復，データセット読み込み，回帰テスト．

   ```text
   fix(simpleqa_verified): add tested non-browsing baseline
   ```

2. F1 scorer，grader設定，Tavily Web検索agent，実行制約，単体テスト．

   ```text
   feat(simpleqa_verified): add Tavily web research solver
   ```

3. 実行例，比較条件，評価結果，制約をREADMEへ反映．

   ```text
   docs(simpleqa_verified): document configurations and evaluation results
   ```

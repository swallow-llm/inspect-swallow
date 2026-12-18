# DeepSWE 訂正作業書

`feature/deepswe` の 3コミット（fae7bc9，c67f428，839104e）を計画書 deepswe_survey.md と突き合わせた結果，実装の要修正点が見つかったので報告する．ただし筆者が誤解してるかもしれないので，訂正作業書を受け入れるか，実装を現状維持するかをAIと相談して判断してください．

## 実装の要修正点

### 1. 逆順の再採点とキャッシュの退避・復元を削除してほしい

**現状．** `deep_swe/comparison.py` は，公式の採点と修正版の採点の結果が食い違うと，順番を入れ替えてさらに2回採点する（`reverse_order_check`）．また，採点のたびに `__pycache__` と `.pytest_cache` を退避・復元している（`_CACHE_SCRIPT`，`prepare_comparison`，`TMPDIR` の差し替え）．

**直してほしいこと．** これらを削除し，比較の採点を次の1回だけにしてほしい．加工していない model.patch，元の test.sh，元の環境変数で採点し，結果を `Score.metadata["unmodified_grade"]` に記録する．

**理由．** 採点の順番で結果が変わることはないため．どちらの採点も直前に repo を base に戻すので，残るのは gitignore されたキャッシュだけである．pyc はソースの更新時刻を見て作り直され，test.sh は `-p no:cacheprovider` を付けて pytest のキャッシュを使わない．また，比較の採点はスモークテストが終わったら削除する一時的な機能（=リリースまでには削除する機能）なので，できるだけ小さくしておきたい．

### 2. フックを関数として `harbor_scorer` に渡してほしい

**現状．** DeepSWE 用の処理は3つあり，渡し方がばらばらになっている．

- model.patch の加工：`harbor_scorer(patch_filter="inspect_swallow.deep_swe.patches:filter_model_patch")` のように，関数名を文字列で渡している
- test.sh の書き換え：サンプルの metadata `verifier_script_transform` に関数名を文字列で入れている
- verifier に足す環境変数：サンプルの metadata `verifier_extra_env` に入れている

scorer はこの文字列から `import_module` で関数を読み込んでいる．さらに，共通モジュール `_harbor/scorer.py` が `inspect_swallow.deep_swe.comparison` を import している（188行目，226行目）．

**直してほしいこと．** 計画書どおり，`harbor_scorer` の引数に次の3つの関数を直接渡す形にしてほしい．

- model.patch を加工する関数
- コピー後の `/tests/test.sh` を書き換える関数
- verifier に足す環境変数を返す関数

Python のタスクだけに効かせる判定は，DeepSWE 側の関数がサンプルの metadata（言語など）を見て行う．あわせて，`_harbor/scorer.py` から `inspect_swallow.deep_swe` を import しないようにしてほしい．comparison モジュールは `_harbor/scorer.py` の中に private な関数として置けばよい．

**注意．** swebench_pro は追加した3つの引数を渡さないので，引数を渡さない場合の挙動は現在と変わらないようにしてほしい．

### 3. reward = -1 を例外にするかどうかを専用の引数で切り替えてほしい

**現状．** `_harbor/scorer.py` 208行目で `if patch_filter is not None and reward_value < 0` と判定している．つまり「model.patch の加工関数が渡されているか」で -1 を例外にするかを決めている．reward = -1 のハンドリングと model.patch の加工は別の話なので，加工関数を渡さずに -1 だけ例外にしたいタスクでは使えない．

**直してほしいこと．** `harbor_scorer` に -1 を例外にするための bool 引数を足してほしい．既定は無効で，DeepSWE だけで有効にする．

**仕様．** 計画書の「実装計画 > 共通モジュール `_harbor/` の変更」のとおり．-1 は例外にして採点対象外にする．

### 4. `converters.py` の `service.networks = None` を削除してほしい

**現状．** `_harbor/converters.py` 132行目で，`networks` を指定したサービスから `networks` を消し，`network_mode: none` を強制している．上流の inspect_harbor では，`networks` を指定したサービスには手を付けない．

**直してほしいこと．** この行を削除し，上流と同じく `networks` を指定したサービスを飛ばす処理に戻してほしい．

**理由．** 計画にない共通モジュールの挙動変更のため．DeepSWE の113問と SWE-bench Pro の731問はどちらも Dockerfile だけで docker-compose.yaml を持たないので，戻しても両者の挙動は変わらない．なお，同じコミットで入った「agent と verifier の実効値が異なればエラー」（両方向）はそのままでよい．計画書もこれに合わせて直した．

## 修正後に確認してほしいこと

- `uv run pytest tests/harbor tests/deep_swe` が通ること．1〜4に合わせてテストも直す
- swebench_pro の731問を読み込んだ結果（compose 設定と metadata）が main と一致すること

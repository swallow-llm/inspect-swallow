# inspect_swallow

[inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai) 等を用いてツール使用型ベンチマークを評価するためのpythonパッケージ

## 各ベンチマーク評価コマンド実行例

### browse_comp

`openai`系の商用モデルだと以下の設定では動きません。

```sh
inspect eval inspect_swallow/browse_comp \
  --model openrouter/openai/gpt-oss-20b \
  --limit 5 \
  -T with_browsing=true \
  --sandbox daytona \
  --max-connections 1
```

## 新規ベンチマーク追加方法

1. `src/inspect_swallow`直下に、フォルダを追加してその中に`Task`,`Solver`,`Scorer`等を追加していく。
2. `src/inspect_swallow/_registry.py`で追加したベンチマークを登録
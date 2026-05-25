# inspect_swallow

[inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai) 等を用いてツール使用型ベンチマークを評価するためのpythonパッケージ

## 各ベンチマーク評価コマンド実行例

### browse_comp

```sh
inspect eval inspect_swallow/browse_comp \
  --model openrouter/openai/gpt-oss-20b \
  --limit 5 \
  -T with_browsing=true \
  --sandbox daytona \
  --max-connections 1
```

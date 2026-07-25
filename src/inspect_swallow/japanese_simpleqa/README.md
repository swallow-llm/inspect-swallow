# Japanese SimpleQA with Web Research

Japanese SimpleQA は，日本語のニッチな短文質問応答における事実性を評価するベンチマークです。三上 and 鈴木, NL266 に基づき，オリジナル 3,000 問から 1,000 問を乱択して評価します。

この Inspect Swallow タスクは，SimpleQA Verified Web 検索対応版をもとにした ReAct agent 評価です。Web 検索には Tavily ベースの `web_search` と `web_browse` を使い，OpenAI API 内蔵の Web 検索ツールは使用しません。採点は LLM-as-a-Judge による F1 score を用います。

Task ID: `inspect_swallow/japanese_simpleqa`

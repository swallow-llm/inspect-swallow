# SimpleQA Verified with Web Research

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for short-form factuality.
This Inspect Swallow task extends the [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) implementation with optional web research and a response-format instruction, keeping its grading protocol and dataset unchanged.  
The original non-browsing condition remains the default.

Task ID: `inspect_swallow/simpleqa_verified`

## Difference from default implementation

This task extends the `inspect_evals/simpleqa` implementation as follows:

* Adds an optional `react` web research agent using the `web_search` and `tavily_extract` tools.
* Keeps OpenAI built-in web search out of the default tool configuration.
* Adds `CompactionEdit`, retaining the most recent tool uses.
* Sets a 50-message limit for each sample.
* Appends a response-format instruction to the user prompt by default.
* Adds an experimental `accept_plain_text_answer` option for models that answer in plain text instead of calling `submit()`.
* Extends the `tool` scorer to also report the `f_score` following the SimpleQA paper [Wei+, arXiv24](https://arxiv.org/abs/2411.04368) (see [Scorer](#scorer)).

The grading protocol and dataset are unchanged.

## Target Models

Non-browsing evaluation works with standard chat models.  
Web research requires a model with **basic information retrieval ability**.

## Usage

### Installation

Refer to the package README.

### Required API keys

Set the API key for the grader model you use (e.g. `OPENAI_API_KEY` for `openai/gpt-5.4-mini`).  
Web research also requires a web-search API key such as `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The non-browsing condition and the response-format instruction are enabled by default. Bind a capable grader to the `grader` model role:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --model-role grader=openai/gpt-5.4-mini \
  --limit 10
```

Enable web research with the recommended Tavily API configuration:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true
```

Enable Tavily's AI-generated search answer and disable page extraction for the search-only ablation:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true \
  -T 'search_providers={"tavily":{"include_answer":true}}' \
  -T 'browsing_providers={"tavily":false}'
```

## Parameters

### Task config

| Parameter | Type | Default | Description |
|---|---|---|---|
| `scorer` | `"tool" \| "original"` | `"tool"` | Grader: `tool` (schema tool-calling) or `original` (paper A/B/C string matching); see [Scorer](#scorer) |
| `grade_parse` | `"strict" \| "paper"` | `"strict"` | Grade extraction for the original scorer; ignored when `scorer="tool"` |
| `with_browsing` | `bool` | `false` | Enable the web research agent |
| `search_providers` | `str \| dict \| list \| None` | `{"tavily":{"include_answer":false}}` | Web search provider configuration |
| `browsing_providers` | `dict \| None` | See [browsing_providers](#browsing_providers) | Page browsing tool configuration |
| `with_answer_format` | `bool` | `true` | Append the response-format instruction to the user prompt |
| `accept_plain_text_answer` | `bool` | `false` | Experimental: Also end the web research agent when the model replies with a plain-text final answer (`Exact Answer: ...`) instead of calling `submit()`. Requires `with_browsing` and `with_answer_format` |
| `exclude_leak_domains` | `bool \| list[str]` | `false` | Tavily only: block domains hosting leaked answers (see [exclude_leak_domains](#exclude_leak_domains)) |

The response-format instruction asks the model to respond with an explanation, a final answer, and a confidence score.

### search_providers

Controls the backend and options used by `web_search`. The benchmark default uses only Tavily and disables its AI-generated answer:

```bash
-T 'search_providers={"tavily": {"include_answer": False}}'
```

[Tavily Search API parameters](https://docs.tavily.com/documentation/api-reference/introduction) can be supplied in the same mapping.

```bash
-T 'search_providers={"tavily": {"include_answer": False, "search_depth": "advanced", "max_results": 10}}'
```

You can also specify internal/external providers supported by Inspect AI's built-in web search functionality. See [Web Search](https://inspect.aisi.org.uk/tools-standard.html).

### browsing_providers

Controls the tools available for reading web page content:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format":"text","extract_depth":"advanced"}` | Configure `tavily_extract`; use `false` to disable it |

Inspect AI's built-in Chromium `web_browser` tool is not available.

### exclude_leak_domains

Set `exclude_leak_domains: true` to block the default domains listed in `DEFAULT_LEAK_DOMAINS`, or pass your own list. Subdomains are blocked too. It takes effect only with `with_browsing: true`.

This works with Tavily only: the domains are appended to `exclude_domains` of Tavily Search, and `tavily_extract` refuses URLs on them. Other search providers are not filtered; a warning is logged when they are enabled.

## Scorer

Both scorers use the same grading protocol as upstream (refer to [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) for grading behaviour); the reported metrics differ:

* `tool` (default): grader submits `CORRECT`/`INCORRECT`/`NOT_ATTEMPTED` via a schema-validated tool call. Reports `accuracy`, `stderr`, the `f_score`, and the correct/incorrect/not_attempted breakdown.
* `original`: upstream-identical string-matching scorer; reports the `f_score` and the breakdown.

The grader model is configured via the `grader` model role:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model-role grader=openai/gpt-5.4-mini
```

## Dataset

The dataset is exactly the same as in the upstream implementation. Refer to [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) for details.

## Evaluation Report

All results below use task version `6-E`. Models run via OpenRouter. Responses are graded by the `tool` scorer with GPT-5.4-mini as the grader. The primary metric is the `f_score`.

We ablate two axes: the response-format instruction (`with_answer_format`) and web research.

| Model | Response format | Web search | Web browse | N | Correct | Incorrect | Not attempted | Acc-given-att. | F-score |
|---|---|---|---|---|---|---|---|---|---|
| gpt-oss-120b | off | – | – | 1000 | 0.114 | 0.859 | 0.027 | 0.117 | 0.116 |
| gpt-oss-120b | on | – | – | 1000 | 0.131 | 0.852 | 0.017 | 0.133 | 0.132 |
| gpt-oss-120b | on | Tavily (AI answer) | – | 200 | 0.955 | 0.035 | 0.010 | 0.965 | 0.960 |
| gpt-oss-120b | on | Tavily | Tavily Extract | 200 | 0.970 | 0.025 | 0.005 | 0.975 | 0.972 |
| claude-sonnet-4.5 | off | – | – | 1000 | 0.226 | 0.271 | 0.503 | 0.455 | 0.302 |
| claude-sonnet-4.5 | on | – | – | 1000 | 0.305 | 0.424 | 0.271 | 0.418 | 0.353 |
| claude-sonnet-4.5 | on | Tavily (AI answer) | – | 200 | 0.950 | 0.050 | 0.000 | 0.950 | 0.950 |
| claude-sonnet-4.5 | on | Tavily | Tavily Extract | 200 | 0.965 | 0.035 | 0.000 | 0.965 | 0.965 |

The [SimpleQA Verified Leaderboard](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified) reports `f_score` 0.131 for gpt-oss-120b and 0.292 for Claude Sonnet 4.5. Our no-tool F-scores (0.116--0.132 and 0.302--0.353 respectively, depending on the response-format instruction) are in the same range.

The response-format instruction pushes the model to commit to an answer, reducing `not_attempted`. The `f_score` is not affected much, but accuracy (`correct`) tends to improve.

Enabling web research raises accuracy to near-perfect levels. Search results with the AI-generated answer alone perform about the same as full web search plus page extraction.

The 200-sample rows use a subset of the full 1000-question dataset and therefore carry non-trivial sampling error.

## Changelog

### Before 4-C

* See the [upstream `inspect_evals` changelog](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/src/inspect_evals/simpleqa/README.md).

### 5-D

* Added optional web research agent. Chromium `web_browser` is not supported.
* Added context compaction and a message limit.

### 6-E

* Extended the `tool` scorer to also report the `f_score`.
* Simplified the web research agent to a plain `react` agent (removed the custom prompt).
* Added `with_answer_format` to toggle the response-format instruction (default on).

### 6-F

* Added `accept_plain_text_answer` option.
* Added `exclude_leak_domains` to block domains hosting leaked answers. Disabled by default.

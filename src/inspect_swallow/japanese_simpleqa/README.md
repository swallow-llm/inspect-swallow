# Japanese SimpleQA with Web Research

[Japanese SimpleQA](https://github.com/pfnet-research/japanese-simpleqa/) is a
benchmark for evaluating short-form factuality on niche Japanese questions.
This Inspect Swallow task is a copy of `inspect_swallow/simpleqa_verified` with
only the dataset and the model-visible language changed. It optionally allows
web browsing; the non-browsing condition is the default.

Task ID: `inspect_swallow/japanese_simpleqa`

## Differences from SimpleQA Verified implementation

This task differs from `inspect_swallow/simpleqa_verified` in exactly two ways:

* Replaces the dataset with the Japanese SimpleQA dataset. See [Dataset](#dataset) for details.
* Translates every model-visible string into Japanese: the react agent prompts, the answer format instruction, and the web browsing tool descriptions.

The scorer (i.e., the grading prompt) stays in English.

## Target Models

Non-browsing evaluation works with standard chat models.
Web research requires a model with basic information retrieval ability.

## Usage

### Installation

Refer to the package README.

### Required API keys

Set the API key for the grader model you use (e.g. `OPENAI_API_KEY` for
`openai/gpt-5.4-mini`). Web research also requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The non-browsing condition is the default. Bind a capable grader to the `grader` model role.
By default the task loads the full 3,000-question dataset; add `--sample-shuffle 42 --limit 1000` to limit the run to a fixed 1,000-question subset.

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model provider/model-name \
  --model-role grader=openai/gpt-5.4-mini \
  --sample-shuffle 42 \
  --limit 1000
```

Enable web research with the recommended Tavily API configuration:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model provider/model-name \
  --model-role grader=openai/gpt-5.4-mini \
  -T with_browsing=true
```

## Parameters

### Task config

| Parameter | Type | Default | Description |
|---|---|---|---|
| `scorer` | `"tool" \| "original"` | `"tool"` | Grader: `tool` (schema tool-calling) or `original` (A/B/C string matching); see [Scorer](#scorer) |
| `grade_parse` | `"strict" \| "paper"` | `"strict"` | Grade extraction for the original scorer; ignored when `scorer="tool"` |
| `with_browsing` | `bool` | `false` | Enable the web research agent |
| `search_providers` | `str \| dict \| list \| None` | `{"tavily":{"include_answer":false}}` | Web search provider configuration |
| `browsing_providers` | `dict \| None` | See [browsing_providers](#browsing_providers) | Page browsing tool configuration |
| `with_answer_format` | `bool` | `true` | Append the response-format task instruction to the user prompt |
| `accept_plain_text_answer` | `bool` | `false` | Experimental: Also end the web research agent when the model replies with a plain-text final answer (`最終回答: ...`) instead of calling `submit()`. Requires `with_browsing` and `with_answer_format` |
| `exclude_leak_domains` | `bool \| list[str]` | `false` | Tavily only: block domains hosting leaked answers (see [exclude_leak_domains](#exclude_leak_domains)) |

### search_providers

Controls the backend and options used by `web_search`.
The benchmark default uses only Tavily and disables its AI-generated answer:

```python
{"tavily": {"include_answer": False}}
```

OpenAI API built-in web search is not used by the default tool configuration.
Tavily Search API parameters can be supplied in the same mapping.

### browsing_providers

Controls the tools available for reading web page content:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format":"text","extract_depth":"advanced"}` | Configure `tavily_extract`; use `false` to disable it |

Inspect AI's built-in Chromium `web_browser` tool is not available in this task.

### exclude_leak_domains

Set `exclude_leak_domains: true` to block the default domains listed in `DEFAULT_LEAK_DOMAINS`, or pass your own list. Subdomains are blocked too. It takes effect only with `with_browsing: true`.

This works with Tavily only: the domains are appended to `exclude_domains` of Tavily Search, and `tavily_extract` refuses URLs on them. Other search providers are not filtered; a warning is logged when they are enabled.

## Scorer

The primary metric is accuracy, computed by an LLM-as-a-Judge grader.

* `tool` (default): grader submits `CORRECT`/`INCORRECT`/`NOT_ATTEMPTED` via a schema-validated tool call. Reports `accuracy`, `stderr`, `f_score`, and the correct/incorrect/not_attempted breakdown.
* `original`: A/B/C string-matching scorer. Reports the SimpleQA metric set including `f_score`.

The grader model is configured via the `grader` model role:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model-role grader=openai/gpt-5.4-mini
```

## Dataset

The packaged dataset is copied from
[`pfnet-research/japanese-simpleqa`](https://github.com/pfnet-research/japanese-simpleqa/). It is licensed under Apache 2.0.

### Citation

```bibtex
@techreport{oai:ipsj.nii.ac.jp:02006071,
 author = {三上,裕明 and 鈴木,脩司},
 issue = {16},
 month = {Dec},
 title = {Japanese SimpleQA: 日本語における事実に基づいた回答能力の評価ベンチマーク},
 year = {2025}
}
```

## Evaluation Report

Results of version 1-A.

| Model | Reasoning | Samples | Web Search Tool| Web Browse Tool	|  F1 % (ours) | F1 % (official) | Diff (pt) |
|---|---|---|---|---|---|---|---|
| `openai/GPT-5` | medium | 200 | No | No |  46.5 | 48.0 | -1.5 |
| `vllm/Qwen/Qwen3-32B` | on | 200 | tavily w/o AI answer	|	tavily extract API | 84.8 | 40.0 | +44.8 |

Note that `vllm/Qwen/Qwen3-32B` was run with context length of 131072 using YaRN.

Samples are a subset of the full 3000-task dataset, so the numbers carry a non-trivial sampling error.

Sources for the official scores:

* Table 4 and 5 of https://ipsj.ixsq.nii.ac.jp/records/2006071



## Changelog

### 1-B - 2026-10-29

* Added `exclude_leak_domains` to block domains hosting leaked answers. Disabled by default.
* Added `accept_plain_text_answer` option.

### 1-A - 2026-07-27

* Added Japanese SimpleQA as `inspect_swallow/japanese_simpleqa`, copied from `inspect_swallow/simpleqa_verified` 6-E.
* Replaced the dataset with Japanese SimpleQA.
* Translated the model-visible prompts and tool descriptions into Japanese.

# Japanese SimpleQA with Web Research

[Japanese SimpleQA](https://github.com/pfnet-research/japanese-simpleqa/) is a
benchmark for evaluating short-form factuality on niche Japanese question
answering. Based on Mikami and Suzuki, NL266, this task evaluates a fixed random
sample of 1,000 questions from the original 3,000-question dataset.
This Inspect Swallow task is based on the Web research-enabled
`inspect_swallow/simpleqa_verified` implementation, replacing the dataset and
task instruction prompts for Japanese SimpleQA. The non-browsing condition is
the default.

Task ID: `inspect_swallow/japanese_simpleqa`

## Difference from SimpleQA Verified implementation

This task extends `inspect_swallow/simpleqa_verified` as follows:

* Replaces the dataset with the Apache 2.0 licensed Japanese SimpleQA dataset.
* Samples 1,000 questions from the original 3,000 questions with a fixed shuffle seed.
* Uses Japanese task instructions, answer format instructions, and model-visible tool descriptions.
* Keeps the Web search tool definitions and grading prompts in English where inherited from the base implementation.
* Adds an optional `react` web research agent using `web_search` and `tavily_extract` driven by the Tavily API.
* Keeps OpenAI built-in web search out of the default tool configuration.
* Uses Tavily Search with its AI-generated answer disabled.
* Uses Tavily Extract for page content extraction with text format and advanced extraction depth.
* Does not configure a sandbox.
* Sets a 50-message limit for each sample.
* Defaults the `grader` model role to `openai/gpt-5.4-mini` with medium reasoning effort.

The task category is niche question answering. No category-level aggregation is reported.

## Target Models

Non-browsing evaluation works with standard chat models.
Web research requires a model with basic information retrieval ability.

The planned evaluation settings are:

* GPT-5 with medium reasoning, OpenAI.
* Qwen3-32B with reasoning off, vLLM.

When scores are available, compare them with the accuracy results in Table 4 of
三上 and 鈴木, NL266. For Qwen3-32B with Web search enabled, compare against the
paper's `w/ RAG` result.

## Usage

### Installation

Refer to the package README.

### Required API keys

Set the API key for the grader model you use. The default grader is
`openai/gpt-5.4-mini`, so `OPENAI_API_KEY` is required unless you override the
`grader` model role. Web research also requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The original non-browsing condition is the default:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model provider/model-name \
  --limit 10
```

Enable web research with the recommended Tavily API configuration:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true
```

Run the planned GPT-5 web research smoke test:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model openai/gpt-5 \
  --reasoning-effort medium \
  --model-role grader=openai/gpt-5.4-mini \
  --score-on-error \
  --limit 2 \
  -T with_browsing=true
```

The task can also be imported and evaluated as a Python object:

```python
from inspect_ai import eval
from inspect_swallow.japanese_simpleqa import japanese_simpleqa

eval(japanese_simpleqa)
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

### search_providers

Controls the backend and options used by `web_search`.
The benchmark default uses only Tavily and disables its AI-generated answer:

```python
{"tavily": {"include_answer": False}}
```

OpenAI API built-in Web search is not used by the default tool configuration.
Tavily Search API parameters can be supplied in the same mapping.

### browsing_providers

Controls the tools available for reading web page content:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format":"text","extract_depth":"advanced"}` | Configure `tavily_extract`; use `false` to disable it |

Inspect AI's built-in Chromium `web_browser` tool is not available in this task.
Page content is read with Tavily Extract instead, so no sandbox is required.

## Scorer

The primary metric is the SimpleQA F1 score using LLM-as-a-Judge.

Both scorers use an English grading prompt:

* `tool` (default): grader submits `CORRECT`/`INCORRECT`/`NOT_ATTEMPTED` via a schema-validated tool call. Reports `accuracy`, `stderr`, `f_score`, and the correct/incorrect/not_attempted breakdown.
* `original`: A/B/C string-matching scorer. Reports the SimpleQA metric set including `f_score`.

The grader model defaults to `openai/gpt-5.4-mini` with medium reasoning effort.
You can override it with the `grader` model role:

```bash
uv run inspect eval inspect_swallow/japanese_simpleqa \
  --model-role grader=openai/gpt-5.4-mini
```

## Dataset

The packaged dataset is copied from
[`pfnet-research/japanese-simpleqa`](https://github.com/pfnet-research/japanese-simpleqa/).
It is licensed under Apache 2.0.

The loader reads `data/test.jsonl` and maps fields as follows:

| JSONL field | Inspect sample field |
|---|---|
| `question` | `input` |
| `answer` | `target` |
| `urls` | `metadata.urls` |
| `category` | `metadata.category` |

Although the vendored `test.jsonl` contains 3,000 questions, this task evaluates
a fixed 1,000-question subset using `shuffle=True`, `seed=42`, and `limit=1000`.
The vendored `fewshot.jsonl` is included for traceability but is not used by the
current loader.

## Scoring

For each sample, the grader assigns one of:

* `CORRECT`
* `INCORRECT`
* `NOT_ATTEMPTED`

The aggregate metric reports the SimpleQA F1 score:

```text
F1 = 2 * correct * correct_given_attempted / (correct + correct_given_attempted)
```

where `correct` is the fraction of all samples graded correct, and
`correct_given_attempted` is the fraction correct among attempted answers.

## Evaluation Report

**To Be Updated.**

Run the planned evaluations for:

1. GPT-5 with medium reasoning via OpenAI.
2. Qwen3-32B with reasoning off via vLLM.

When Web search is enabled, use the Tavily Search and Tavily Extract configuration
described above. Compare completed scores against 三上 and 鈴木, NL266 Table 4;
for Qwen3-32B with Web search enabled, compare against the `w/ RAG` condition.

## Changelog

### [Before 5-D]

* See the `src/inspect_swallow/simpleqa_verified/README.md`

### [6-D] - 2026-07-25

* Added Japanese SimpleQA as `inspect_swallow/japanese_simpleqa`.
* Replaced the SimpleQA Verified dataset with vendored Japanese SimpleQA JSONL.
* Added fixed 1,000-question sampling from the original 3,000-question dataset.
* Added Japanese task instructions, answer format instructions, and model-visible tool descriptions.
* Set the default grader to `openai/gpt-5.4-mini` with medium reasoning effort.

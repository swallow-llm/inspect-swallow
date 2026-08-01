# SimpleQA Verified with Web Research

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for short-form factuality.
This Inspect Swallow task extends the [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) implementation with optional Tavily web research, keeping its scorers and dataset unchanged.  
The original non-browsing condition remains the default.

Task ID: `inspect_swallow/simpleqa_verified`

## Difference from default implementation

This task extends the Inspect Evals implementation as follows:

* Adds an optional `react` web research agent using the `web_search` and `tavily_extract` tools driven by the Tavily API.
* Keeps OpenAI built-in web search out of the default tool configuration.
* Adds `CompactionEdit`, retaining the most recent tool uses.
* Sets a 50-message limit for each sample.
* Appends a response-format instruction to the user prompt by default (toggle with `with_answer_format`), used with and without browsing.
* Extends the `tool` scorer to also report the SimpleQA `f_score` (see [Scorer](#scorer)).

The grading protocol and dataset are unchanged from [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/); the `original` scorer is upstream-identical.

## Target Models

Non-browsing evaluation works with standard chat models.  
Web research requires a model with **basic information retrieval ability**.

## Usage

### Installation

Refer to the package README.

### Required API keys

Set the API key for the grader model you use (e.g. `OPENAI_API_KEY` for `openai/gpt-5.4-mini`).  
Web research also requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The original non-browsing condition is the default. Bind a capable grader to the `grader` model role:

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

The task can also be imported and evaluated as a Python object:

```python
from inspect_ai import eval
from inspect_swallow.simpleqa_verified import simpleqa_verified

eval(simpleqa_verified)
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
| `with_answer_format` | `bool` | `true` | Append the response-format task instruction to the user prompt |

### search_providers

Controls the backend and options used by `web_search`. The benchmark default uses only Tavily and disables its AI-generated answer:

```python
{"tavily": {"include_answer": False}}
```

The search-only ablation enables that answer explicitly:

```bash
-T 'search_providers={"tavily":{"include_answer":true}}'
```

Tavily Search API parameters can be supplied in the same mapping.

### browsing_providers

Controls the tools available for reading web page content:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format":"text","extract_depth":"advanced"}` | Configure `tavily_extract`; use `false` to disable it |

Inspect AI's built-in Chromium `web_browser` tool is not available.

## Scorer

Both scorers use the same grading protocol as upstream (refer to [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) for grading behaviour); the reported metrics differ:

* `tool` (default): grader submits `CORRECT`/`INCORRECT`/`NOT_ATTEMPTED` via a schema-validated tool call. Reports `accuracy`, `stderr`, the SimpleQA `f_score`, and the correct/incorrect/not_attempted breakdown.
* `original`: upstream-identical string-matching scorer; reports the SimpleQA metric set including `f_score`.

The grader model is configured via the `grader` model role:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model-role grader=openai/gpt-5.4-mini
```

## Dataset

The dataset is exactly the same as in the official implementation. Refer to [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) for details.

## Scoring

Refer to [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/) for the grading protocol and metric definitions.

## Evaluation Report
| Task Version | Model | Reasoning | Samples | Web Search Tool	| Web Browse Tool | Accuracy (ours) |
|---|---|---|---|---|---|---|
| 4-C |`openrouter/openai/gpt-oss-120b` | medium | 1000 | なし | なし | 0.118 | 
| 6-E |  `openrouter/openai/gpt-oss-120b` | medium | 200 | tavily with AI answer | なし | 0.955 | 
| 6-E | `openrouter/openai/gpt-oss-120b` | medium | 200 | tavily w/o AI answer | tavily extract API | 0.970 |
| 4-C | `openrouter/anthropic/claude-sonnet-4.5` | on | 1000 | なし | なし | 0.225 |
| 6-E | `openrouter/anthropic/claude-sonnet-4.5` | on | 200 | tavily with AI answer | なし | 0.950 |
| 6-E | `openrouter/anthropic/claude-sonnet-4.5` | on | 200 | tavily w/o AI answer | tavily extract API | 0.965 |

Note that here we use accuracy as the primary metric, while the official leaderboard such as [SimpleQA Verified Leaderboard](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified) uses f_score.

Samples are a subset of the full 1000-task dataset, so those that did not run on the full dataset carry a non-trivial sampling error.

## Changelog

### Before 4-C

* See the [upstream `inspect_evals` changelog](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/src/inspect_evals/simpleqa/README.md).

### 5-D

* Added the SimpleQA Verified benchmark with non-browsing as the default.
* Added optional Tavily web research using Tavily Search and Tavily Extract.
* Chromium `web_browser` is not supported.
* Added context compaction and a 50-message limit.
* Kept the original SimpleQA A/B/C scorer and f_score unchanged.

### 6-E

* Restored the upstream scorer selection (`tool` default / `original`) with regex grade parsing and `grade_parse`; the grader is bound via the `grader` model role (removed the `scorer_model` parameter).
* Extended the `tool` scorer to also report the SimpleQA `f_score`.
* Simplified the web research agent to a plain `react` agent (removed the custom prompt).
* Added `with_answer_format` to toggle the response-format instruction (default on), applied with and without browsing.

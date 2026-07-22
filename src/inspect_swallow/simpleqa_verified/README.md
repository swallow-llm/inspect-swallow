# SimpleQA Verified with Web Research

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for short-form factuality. This Inspect Swallow
task extends the Inspect Evals implementation with optional Tavily web research
while retaining the original non-browsing condition.

Task ID: `inspect_swallow/simpleqa_verified`

## Difference from default implementation

This task extends the Inspect Evals implementation as follows:

* Preserves the original non-browsing condition as the default.
* Adds an optional SimpleQA-specific `react` web research agent using the
  existing Inspect Swallow `web_search` and `tavily_extract` tools.
* Restricts the default search provider to Tavily Search and disables its
  AI-generated answer.
* Uses Tavily Extract with plain-text output and advanced extraction depth.
* Keeps OpenAI built-in web search and the Chromium `web_browser` out of the
  default tool configuration.
* Runs without a sandbox because Tavily Extract does not require one.
* Adds `CompactionEdit`, retaining the five most recent tool uses to control
  context growth during web research.
* Sets a 50-message limit for each sample.
* Uses GPT-5.4-mini with medium reasoning as the default LLM judge.
* Uses the original SimpleQA A/B/C judging protocol and reports its F1 score.

## Target Models

Non-browsing evaluation works with standard chat models. Web research requires
a model with reliable tool-use ability and enough context for multi-step web
research. Automatic compaction is enabled to reduce context overflow risk.

## Usage

### Installation

Refer to the package README.

### Default configurations

The task uses the following defaults:

* Web research: disabled.
* Web Search when enabled: Tavily Search with `include_answer: false`.
* Web Browsing when enabled: Tavily Extract with `format: text` and
  `extract_depth: advanced`.
* OpenAI built-in web search: not configured.
* Chromium `web_browser`: disabled.
* Sandbox: disabled.
* Message limit: 50 per sample.
* Scorer: GPT-5.4-mini with medium reasoning.

```python
search_providers = {"tavily": {"include_answer": False}}
browsing_providers = {
    "tavily": {"format": "text", "extract_depth": "advanced"},
    "web_browser": False,
}
```

### Required API keys

Set `OPENAI_API_KEY` for the default GPT-5.4-mini grader. Web research also
requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The original non-browsing condition is the default:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10
```

Enable the recommended web research condition with Tavily's AI-generated
answer disabled and advanced plain-text extraction enabled:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true
```

Enable Tavily's AI-generated search answer and disable page extraction for the
search-only ablation:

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
| `scorer_model` | `str \| dict \| Model \| None` | `openai/gpt-5.4-mini`, medium | Grader model and optional generation config |
| `with_browsing` | `bool` | `false` | Enable the SimpleQA web research agent |
| `search_providers` | `str \| dict \| list \| None` | `{"tavily":{"include_answer":false}}` | Web search provider configuration |
| `browsing_providers` | `dict \| None` | Tavily Extract, advanced text; `web_browser=false` | Page browsing tool configuration |

### search_providers

Controls the backend and options used by `web_search`. The benchmark default
uses only Tavily and disables its AI-generated answer:

```python
{"tavily": {"include_answer": False}}
```

The search-only ablation enables that answer explicitly:

```bash
-T 'search_providers={"tavily":{"include_answer":true}}'
```

Tavily Search API parameters can be supplied in the same mapping. OpenAI's
built-in search provider is intentionally absent from the benchmark default.

### browsing_providers

Controls the tools available for reading web page content:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format":"text","extract_depth":"advanced"}` | Configure `tavily_extract`; use `false` to disable it |
| `web_browser` | `bool` | `false` | Chromium browser; disabled by the benchmark configuration |

The default Tavily Extract configuration requires no sandbox. To disable page
extraction for the search-only ablation:

```bash
-T 'browsing_providers={"tavily":false}'
```

## Scorer model

The default scorer is `openai/gpt-5.4-mini` with
`reasoning_effort="medium"`. Override it with either a model string or a
one-entry mapping containing GenerateConfig options:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  -T scorer_model=openai/another-model

uv run inspect eval inspect_swallow/simpleqa_verified \
  -T 'scorer_model={"openai/gpt-5.4-mini":{"reasoning_effort":"high"}}'
```

## Dataset

The task loads Google's official CSV at a pinned full commit SHA. It maps
`problem` to the model input and `answer` to the scoring target, retaining the
remaining fields as sample metadata.

The dataset contains 1,000 questions and is licensed under the MIT License.

## Scoring

The LLM judge uses the original SimpleQA protocol and returns `A`, `B`, or `C`
as plain text, corresponding to:

* `CORRECT`
* `INCORRECT`
* `NOT_ATTEMPTED`

The per-sample grade is converted to the SimpleQA score representation. The
aggregate reports:

* correct
* incorrect
* not attempted
* attempted
* correct given attempted
* F1 score

F1 is the harmonic mean of overall correctness and correctness given attempted.
No topic or answer-type category aggregation is performed.

## Evaluation Report

**To Be Updated.**

The planned comparison evaluates gpt-oss-120b with medium reasoning and Claude
Sonnet 4.5 with reasoning enabled under three conditions:

1. Web research off.
2. Tavily Search AI answer on, page extraction off.
3. Tavily Search AI answer off, Tavily Extract on.

Run small samples before the full 1,000-question evaluation. Record F1,
correctness, attempted rate, and correctness given attempted using the same
dataset revision and grader configuration for every condition.

## Changelog

### 1-A

* Added the SimpleQA Verified benchmark with non-browsing as the default.
* Added optional Tavily web research using Tavily Search and Tavily Extract.
* Disabled Tavily's AI-generated answer and Chromium browsing by default.
* Added context compaction and a 50-message limit.
* Set GPT-5.4-mini with medium reasoning as the default grader.
* Implemented the original SimpleQA A/B/C LLM-as-a-Judge protocol and F1 score.

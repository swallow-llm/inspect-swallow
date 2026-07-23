# SimpleQA Verified with Web Research

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for short-form factuality. This Inspect Swallow
task extends the [inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/)
implementation with optional Tavily web research, keeping its scorers and
dataset unchanged. The original non-browsing condition remains the default.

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

The scorers, grading protocol, and dataset are unchanged from upstream (see
[Scorer](#scorer), [Scoring](#scoring), and [Dataset](#dataset)).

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
* Scorer: `tool` (schema tool-calling grader; reports accuracy/stderr).
* Grader model: taken from the `grader` model role (not hardcoded).

```python
search_providers = {"tavily": {"include_answer": False}}
browsing_providers = {
    "tavily": {"format": "text", "extract_depth": "advanced"},
    "web_browser": False,
}
```

### Required API keys

The grader is chosen via the `grader` model role, so set the API key for
whichever model you bind to it (e.g. `OPENAI_API_KEY` for
`openai/gpt-5.4-mini`). Web research also requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

### Running evaluations

The original non-browsing condition is the default. Bind a capable grader to
the `grader` model role:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --model-role grader=openai/gpt-5.4-mini \
  --limit 10
```

To reproduce the paper's F-score, use the original string-matching scorer:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --model-role grader=openai/gpt-5.4-mini \
  -T scorer=original \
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
| `scorer` | `"tool" \| "original"` | `"tool"` | Grader: `tool` (schema tool-calling, accuracy/stderr) or `original` (paper A/B/C, f_score) |
| `grade_parse` | `"strict" \| "paper"` | `"strict"` | Grade extraction for the original scorer; ignored when `scorer="tool"` |
| `with_browsing` | `bool` | `false` | Enable the SimpleQA web research agent |
| `search_providers` | `str \| dict \| list \| None` | `{"tavily":{"include_answer":false}}` | Web search provider configuration |
| `browsing_providers` | `dict \| None` | Tavily Extract, advanced text; `web_browser=false` | Page browsing tool configuration |

The grader model is selected through the `grader` model role, not a task
parameter (see [Scorer](#scorer)).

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
| `web_browser` | `false` | `false` | Not supported by this task; setting it to `true` raises an error |

The Chromium `web_browser` tool needs a sandbox running the inspect
tool-support image, which this task does not configure, so it is rejected
rather than silently failing. Use `tavily_extract` for page content. The
default Tavily Extract configuration requires no sandbox. To disable page
extraction for the search-only ablation:

```bash
-T 'browsing_providers={"tavily":false}'
```

## Scorer

The two upstream scorers are exposed unchanged, selected via `-T scorer=`:
`tool` (default; reports `accuracy`/`stderr`) and `original` (the paper's A/B/C
string-matching scorer; reports `f_score`, with `grade_parse` = `strict` or
`paper`). Only `original` produces the SimpleQA F-score. Refer to
[inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/)
for the scorer behaviour and metric definitions.

The grader model is not hardcoded; bind it to the `grader` model role. Any
grader generation config (e.g. `reasoning_effort`) is supplied through that
role, not a task parameter:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model-role grader=openai/gpt-5.4-mini
```

If no model is bound to the `grader` role, the evaluated model is used for
grading, which is not recommended for SimpleQA.

## Dataset

The dataset is exactly the same as in the official implementation, loaded from
Google's official CSV at a pinned commit SHA. Refer to
[inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/)
for details.

## Scoring

Both scorers classify each answer as `CORRECT`, `INCORRECT`, or
`NOT_ATTEMPTED`; `tool` reports `accuracy`/`stderr` and `original` reports the
SimpleQA `f_score`. Refer to
[inspect_evals/simpleqa](https://ukgovernmentbeis.github.io/inspect_evals/evals/simpleqa/)
for the grading protocol and metric definitions.

## Evaluation Report

**To Be Updated.**

The planned comparison evaluates gpt-oss-120b with medium reasoning and Claude
Sonnet 4.5 with reasoning enabled under three conditions:

1. Web research off.
2. Tavily Search AI answer on, page extraction off.
3. Tavily Search AI answer off, Tavily Extract on.

Run small samples before the full 1,000-question evaluation. When using
`scorer="original"`, record f_score, correctness, attempted rate, and
correctness given attempted using the same dataset revision and grader
configuration for every condition.

## Changelog

### 1-A

* Added the SimpleQA Verified benchmark with non-browsing as the default.
* Added optional Tavily web research using Tavily Search and Tavily Extract.
* Disabled Tavily's AI-generated answer and Chromium browsing by default.
* Added context compaction and a 50-message limit.
* Selected the grader through the `grader` model role (no hardcoded default).
* Provided both upstream scorers: `tool` (default, accuracy/stderr) and
  `original` (paper A/B/C protocol, f_score) with `strict`/`paper` parsing.

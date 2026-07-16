# SimpleQA Verified with Web Research

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for short-form factuality. This Inspect Swallow
task extends the Inspect Evals implementation with optional Tavily web research
while retaining the original non-browsing condition.

Task ID: `inspect_swallow/simpleqa_verified`

## Implementation

The task provides two answer-generation modes:

* Non-browsing mode uses the evaluated model directly and is the default.
* Web research mode uses a SimpleQA-specific `react` agent with the existing
  Inspect Swallow `web_search` and `tavily_extract` tools.

The default web configuration is deliberately restricted to Tavily:

```python
search_providers = {"tavily": {"include_answer": False}}
browsing_providers = {
    "tavily": {"format": "text", "extract_depth": "advanced"},
    "web_browser": False,
}
```

OpenAI built-in web search and the Chromium web browser are rejected. Tavily
Extract does not require a sandbox, so the task always runs with `sandbox=None`.
Each sample has a 50-message limit.

## Requirements

Set `OPENAI_API_KEY` for the default GPT-5.4-mini grader. Web research also
requires `TAVILY_API_KEY`.

```bash
export OPENAI_API_KEY=your-openai-api-key
export TAVILY_API_KEY=your-tavily-api-key
```

The evaluated model may require an additional provider-specific API key.

## Running the evaluation

### Original non-browsing condition

Web research is disabled by default:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10
```

### Recommended web research condition

This condition disables Tavily's AI-generated search answer and enables
advanced plain-text page extraction:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true
```

### Search-only ablation

This comparison condition enables Tavily's AI-generated search answer and
disables page extraction:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model provider/model-name \
  --limit 10 \
  -T with_browsing=true \
  -T 'search_providers={"tavily":{"include_answer":true}}' \
  -T 'browsing_providers={"tavily":false,"web_browser":false}'
```

## Parameters

| Parameter | Default | Description |
|---|---|---|
| `scorer` | `"tool"` | Structured grader; use `"original"` for the A/B/C protocol |
| `scorer_model` | GPT-5.4-mini, medium | Grader model and optional generation config |
| `with_browsing` | `false` | Enable the SimpleQA web research agent |
| `search_providers` | Tavily, `include_answer=false` | Tavily Search options |
| `browsing_providers` | Tavily Extract, advanced text | Page extraction options |

The grader can be overridden with either a model string or a one-entry mapping:

```bash
-T scorer_model=openai/another-model

-T 'scorer_model={"openai/gpt-5.4-mini":{"reasoning_effort":"high"}}'
```

## Scoring

The default LLM judge is `openai/gpt-5.4-mini` with
`reasoning_effort="medium"`. It uses a required structured tool call to classify
each response as one of:

* `CORRECT`
* `INCORRECT`
* `NOT_ATTEMPTED`

Both the structured and original grader protocols produce the same SimpleQA
score representation. The aggregate reports:

* correct
* incorrect
* not attempted
* attempted
* correct given attempted
* F1 score

F1 is the harmonic mean of overall correctness and correctness given attempted.
No topic or answer-type category aggregation is performed.

## Dataset

The task loads Google's official CSV at a pinned full commit SHA. It maps
`problem` to the model input and `answer` to the scoring target, retaining the
remaining fields as sample metadata.

The dataset contains 1,000 questions and is licensed under the MIT License.

## Verification plan

The final comparison evaluates gpt-oss-120b with medium reasoning and Claude
Sonnet 4.5 with reasoning enabled under three conditions:

1. Web research off.
2. Tavily Search AI answer on, page extraction off.
3. Tavily Search AI answer off, Tavily Extract on.

Run small samples before the full 1,000-question evaluation. Record F1,
correctness, attempted rate, and correctness given attempted using the same
dataset revision and grader configuration for every condition.

## Changelog

### 2-B

* Added optional Tavily web research while preserving non-browsing as default.
* Restricted search to Tavily and disabled Tavily's AI answer by default.
* Added advanced plain-text Tavily Extract browsing without a sandbox.
* Set the per-sample message limit to 50.
* Set GPT-5.4-mini with medium reasoning as the default grader.
* Unified structured and original grader outputs under the SimpleQA F1 metric.

### 1-A

* Added the self-contained non-browsing SimpleQA Verified baseline.

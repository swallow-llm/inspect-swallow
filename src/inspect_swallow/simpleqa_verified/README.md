# SimpleQA Verified

[SimpleQA Verified](https://www.kaggle.com/benchmarks/deepmind/simpleqa-verified)
is a 1,000-question benchmark for evaluating short-form factuality. This task is
adapted from the Inspect Evals implementation and uses an LLM judge to classify
answers as correct, incorrect, or not attempted.

## Usage

Set the API key required by the evaluated model and grader, then run:

```bash
uv run inspect eval inspect_swallow/simpleqa_verified \
  --model openai/gpt-5-mini \
  --model-role grader=openai/gpt-4.1-2025-04-14 \
  --limit 1
```

The default structured scorer requires a grader model that supports tool calls.
Use `-T scorer=original` to use the original letter-based grader protocol.

## Dataset

The task loads the official Google-published CSV at a pinned revision and maps
`problem` to the model input and `answer` to the scoring target. The remaining
fields are retained as sample metadata.

The dataset contains 1,000 questions and is licensed under the MIT License.

## Status

This is the minimal non-browsing implementation. Web search, the 50-message
limit, and the recommended GPT-5.4-mini grader configuration will be added in a
follow-up change.

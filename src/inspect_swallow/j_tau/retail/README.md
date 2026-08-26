# J-tau Retail: A Japanese Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Retail domain of the Japanese-localized [J-tau retail](https://github.com/sbintuitions/j-tau-bench) benchmark, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a retail customer and a customer-support agent in Japanese, and evaluates whether the order database reached the expected state and whether the agent's conversation satisfies the task's natural-language assertions.

Retail is a single-control domain: only the agent calls tools. See the [J-tau overview](../README.md) for shared usage and parameters.

## Usage

A judge model is **required**. Bind it to the `grader` role:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
--model <provider>/<agent-model> \
--model-role user=<provider>/<user-model> \
--model-role grader=<provider>/<judge-model>
```

If the `grader` role is not bound, Inspect falls back to the model being evaluated.

## Scoring

A task is correct when both scorers pass:

* `db_match` — the retail database after the conversation matches the state produced by replaying the task's gold actions
* `nl_assertions_judge` — a judge model grades each of the task's `nl_assertions` individually; the task passes only when all of them are met

The judge prompt is not a verbatim copy of the J-tau one: the response-format instructions are replaced by native function calling, and the natural-language assertions are passed as a bulleted list.

## Evaluation Report

Results of version 1-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), the `grader` model role `openai/gpt-5.4-mini` (reasoning medium), `assistant_json_instruction: none`, 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 114 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 78.1 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 58.8 |
| `openai/gpt-5.5` | medium | 83.3 |

## Changelog

### [1-A] - 2026-08-19

* Ported the Retail domain of J-tau v0.2.0 (commit `567ab58f`).
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.

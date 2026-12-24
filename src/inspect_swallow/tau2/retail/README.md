# Tau2 Retail: A Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Retail domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1`, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between an online-retail customer and a customer-support agent, and evaluates whether the order database reached the expected state and whether the agent's responses satisfy the task's natural-language assertions.

Retail is a single-control domain: only the agent calls tools. See the [Tau2 overview](../README.md) for shared usage and parameters.

## Usage

Refer to the [Tau2 overview](../README.md). Retail needs a `grader` model role for the judge.

## Scoring

112 tasks declare `reward_basis: [DB, NL_ASSERTION]` and 2 declare `[DB]`, so a task is correct when the scorers named in its own basis pass:

* `db_match` — the order database after the conversation matches the state produced by replaying the task's gold actions
* `nl_assertions_judge` — a grader model checks every natural-language assertion; the prompt is taken verbatim from the upstream `evaluator_nl_assertions.py`

40 of the 114 tasks carry non-empty `nl_assertions`; the judge passes the rest without calling a model.

## Known Limitations

6 of the 114 tasks are scored as correct even if the agent does nothing, so scores should be read against a floor of 0.05. Some tasks have also been reported as unsolvable or incorrectly graded; we keep them unchanged to stay aligned with the official implementation.

## Evaluation Report

### Results

Results of version 4-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), the `grader` model role `openai/gpt-5.4-mini` (reasoning medium), 3 epochs (avg@3), a message limit of 200, and `--score-on-error`. Every run completed all 114 tasks in every epoch with no sample errors and no sample hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openai/gpt-5.5` | medium | 87.4 |
| `openrouter/openai/gpt-oss-20b` (CoreWeave) | high | 66.1 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` (DeepInfra) | medium | 87.1 |
| `openrouter/gemma-4-31b-it` (Venice) | medium | 76.6 |
| `openrouter/qwen/qwen3.5-27b` (Alibaba) | medium | 87.1 |

### Ablation: version 4-A against `inspect_evals/tau2` version 3-A

Both versions were measured with the same model and task configurations. Only implementation and resources (instructions, ground truth, etc.) differ. 3-A does not grade natural-language assertions, so it needs no `grader` model role.

| Model | 3-A | 4-A | Δ (pt) |
|---|---|---|---|
| `openai/gpt-5.5` | 83.9 | 87.4 | +3.5 |
| `openrouter/openai/gpt-oss-20b` | 61.1 | 66.1 | +5.0 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` | 82.2 | 87.1 | +4.9 |
| `openrouter/gemma-4-31b-it` | 75.4 | 76.6 | +1.2 |
| `openrouter/qwen/qwen3.5-27b` | 84.8 | 87.1 | +2.3 |

Every model gains, but none by more than five points. The gains are smaller than in airline because [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) v1.0.1 fixed proportionally fewer unsolvable retail tasks, so the achievable score rises less.

## Changelog

### [4-A] - 2026-08-25

* Ported the Retail domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) v1.0.1 (commit `fc0055d`).
* Scoring follows the `reward_basis` declared in the data, and grades natural-language assertions with `nl_assertions_judge`. This replaces the substring match that `inspect_evals/tau2` used to score what the agent communicated.
* Restored `get_item_details`, the 16th tool, from upstream; `inspect_evals/tau2` was missing it.
* Fixed `modify_pending_order_items` applying the last requested variant's price and options to every modified item. The bug is upstream's, and fixing it keeps the gold replay and the agent consistent while removing the dependence on argument order.
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.
* Dropped the user-simulator loop's `temperature=0.0` override.
* Replayed the expected database in its own store so it no longer bloats the eval log.

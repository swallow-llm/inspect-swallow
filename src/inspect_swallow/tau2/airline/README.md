# Tau2 Airline: A Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Airline domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1`, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 50 tasks from the `base` split.
Each task simulates a conversation between an airline customer and a customer-support agent, and evaluates whether the reservation database reached the expected state and whether the required information was communicated to the user.

Airline is a single-control domain: only the agent calls tools. See the [Tau2 overview](../README.md) for shared usage and parameters.

## Usage

Refer to the [Tau2 overview](../README.md).

## Scoring

Every Airline task declares `reward_basis: [DB, COMMUNICATE]`, so a task is correct when both scorers pass:

* `db_match` — the flight database after the conversation matches the state produced by replaying the task's gold actions
* `score_communicated_info` — every `communicate_info` string appears in the agent's messages, using the same substring match as in [inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2)

All 50 tasks also carry `nl_assertions`, but none of them declares `NL_ASSERTION` in its `reward_basis`, so upstream never grades them and neither do we.

## Known Limitations

23 of the 50 tasks are already correct before the agent does anything, and 5 more cannot be solved by following the user instructions, so the effective score range is 0.46–0.90.
See [references/tau2_bench_known_defects.md](../../../../references/tau2_bench_known_defects.md).

## Evaluation Report

### Results

Results of version 4-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 50 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openai/gpt-5.5` | medium | 84.0 |
| `openrouter/openai/gpt-oss-20b` (CoreWeave) | high | 62.0 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` (DeepInfra) | medium | 74.0 |
| `openrouter/gemma-4-31b-it` (Venice) | medium | 62.0 |
| `openrouter/qwen/qwen3.5-27b` (Alibaba) | medium | 82.0 |

### Ablation: version 4-A against `inspect_evals/tau2` version 3-A

Both versions were measured with the same model and task configurations. Only implementation and resources (instructions, ground truth, etc.) differ.

| Model | 3-A | 4-A | Δ (pt) |
|---|---|---|---|
| `openai/gpt-5.5` | 66.0 | 84.0 | +18.0 |
| `openrouter/openai/gpt-oss-20b` | 62.0 | 62.0 | 0.0 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` | 56.0 | 74.0 | +18.0 |
| `openrouter/gemma-4-31b-it` | 52.0 | 62.0 | +10.0 |
| `openrouter/qwen/qwen3.5-27b` | 68.0 | 82.0 | +14.0 |

Every model except gpt-oss-20b gains ten points or more. We attribute most of the gain in 4-A to [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) v1.0.1 fixing tasks that were unsolvable in 3-A, which raises the achievable score. The error-handling changes should barely move the score. They change the handling of two failures: an inference failure is now recorded as an error rather than being scored, while a malformed tool call is returned to the model.

## Changelog

### [4-A] - 2026-08-25

* Ported the Airline domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) v1.0.1 (commit `fc0055d`).
* Scoring follows the `reward_basis` declared in the data instead of a per-domain hard-coded set of scorers.
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.
* Return a validation error message from the reservation tools instead of raising errors, so that a malformed argument no longer ends the conversation.
* Validated the search date and computed the next day as a date.
* Dropped the user-simulator loop's `temperature=0.0` override.

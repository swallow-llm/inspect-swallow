# Tau2 Telecom: A Dual-control Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Telecom domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1`, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 114 tasks from the `base` split of the 2285-task file.
Each task simulates a technical-support call and evaluates the state of the simulated phone after the conversation.

Telecom is a dual-control domain: the simulated user holds the device tools and the agent has to diagnose the fault and guide the user through operating them. See the [Tau2 overview](../README.md) for shared usage and parameters.

## Usage

Refer to the [Tau2 overview](../README.md).

## Scoring

94 of the 114 tasks declare `reward_basis: [ENV_ASSERTION]` and 20 declare `[ENV_ASSERTION, ACTION]`, so a task is correct when the scorers named in its own basis pass:

* `env_assertions` — every environment assertion holds against the phone and the carrier database after the conversation
* `evaluate_required_actions` — every required tool call was made with the expected arguments

No Telecom task is correct before the agent does anything.

## Evaluation Report

### Results

Results of version 4-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 114 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openai/gpt-5.5` | medium | 99.1 |
| `openrouter/openai/gpt-oss-20b` (CoreWeave) | high | 61.4 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` (DeepInfra) | medium | 58.8 |
| `openrouter/gemma-4-31b-it` (Venice) | medium | 65.8 |
| `openrouter/qwen/qwen3.5-27b` (Alibaba) | medium | 99.1 |

### Ablation: version 4-A against `inspect_evals/tau2` version 3-A

Both versions were measured with the same model and task configurations. Only implementation and resources (instructions, ground truth, etc.) differ.

| Model | 3-A | 4-A | Δ (pt) |
|---|---|---|---|
| `openai/gpt-5.5` | 95.6 | 99.1 | +3.5 |
| `openrouter/openai/gpt-oss-20b` | 66.7 | 61.4 | -5.3 |
| `openrouter/nvidia/nemotron-3-super-120b-a12b` | 63.2 | 58.8 | -4.4 |
| `openrouter/gemma-4-31b-it` | 50.0 | 65.8 | +15.8 |
| `openrouter/qwen/qwen3.5-27b` | 97.4 | 99.1 | +1.7 |

Three models gain and two lose, so the differences have no consistent sign. Unlike airline and retail, the telecom tasks are identical in both versions, so none of the gap can come from a task fix.

## Changelog

### [4-A] - 2026-08-25

* Ported the Telecom domain of [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) v1.0.1 (commit `fc0055d`).
* Scoring follows the `reward_basis` declared in the data instead of a per-domain hard-coded set of scorers.
* `set_apn_settings` now returns a tool response for invalid input instead of raising a validation error out of the tool.
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.
* Dropped the user-simulator loop's `temperature=0.0` override.

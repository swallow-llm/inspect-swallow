# J-tau Airline: A Japanese Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Airline domain of the Japanese-localized [J-tau airline](https://github.com/sbintuitions/j-tau-bench) benchmark, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 50 tasks from the `base` split.
Each task simulates a conversation between an airline customer and a customer-support agent in Japanese, and evaluates whether the reservation database reached the expected state and whether the required information was communicated to the user.

Airline is a single-control domain: only the agent calls tools. See the [J-tau overview](../README.md) for shared usage and parameters.

## Usage

Refer to the [J-tau overview](../README.md).

## Scoring

A task is correct when both scorers pass:

* `db_match` — the flight database after the conversation matches the state produced by replaying the task's gold actions
* `score_communicated_info` — every `communicate_info` string appears in the agent's messages, using the same substring match as in [inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2)

## Evaluation Report

Results of version 1-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), `assistant_json_instruction: none`, 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 50 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 80.0 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 50.0 |
| `openai/gpt-5.5` | medium | 90.0 |

## Changelog

### [1-A] - 2026-08-19

* Ported the Airline domain of J-tau v0.2.0 (commit `567ab58f`).
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.
* Return a validation error message from the reservation tools instead of raising, so that a malformed `flights`, `passengers`, or `payment_methods` entry is reported to the model instead of ending the sample.

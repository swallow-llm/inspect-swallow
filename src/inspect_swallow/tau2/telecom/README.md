# Tau2 Telecom: A Dual-control Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Telecom domain of [tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1`, using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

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

No evaluation run has been recorded yet.

## Changelog

### [4-A] - 2026-08-25

* Ported the Telecom domain of tau2-bench v1.0.1 (commit `fc0055d`).
* Scoring follows the `reward_basis` declared in the data instead of a per-domain hard-coded set of scorers.
* `set_apn_settings` now returns a tool response for invalid input instead of raising a validation error out of the tool.
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.
* Dropped the user-simulator loop's `temperature=0.0` override.

# J-tau Telecom: A Japanese Customer-support Agent Benchmark

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
This evaluation ports the Telecom domain of the Japanese-localized [J-tau telecom](https://github.com/sbintuitions/j-tau-bench) benchmark ([日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154)), using the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) as the reference for the agent loop and the scorers.

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a telecom customer and a customer-support agent in Japanese, and evaluates whether the required actions were performed and the expected final environment state was reached.

Telecom is a dual-control domain: the simulated user has its own device tools and the agent has to guide the user through operating them. See the [J-tau overview](../README.md) for shared usage and parameters.

## Usage

Refer to the [J-tau overview](../README.md).

## Scoring

The final environment state is compared to the desired end state, and the task is considered successful if they match. Refer to [inspect_evals/tau2](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/tau2) for details.

## Evaluation Report

### Ablation: assistant system instructions

Results of version 2-B. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), 1 epoch, a message limit of 200, and `--score-on-error`.

`upstream` and `none` are values of the `assistant_json_instruction` task parameter. `upstream` keeps the J-tau system instruction verbatim; `none` drops its closing sentence 「出力は必ず有効なJSONのみを生成するようにしてください。」

| Model | Reasoning | Pass@1 % (`upstream`) | Pass@1 % (`none`) | Diff (pt) |
|---|---|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 36.0 | 67.5 | +31.6 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 30.7 | 46.5 | +15.8 |
| `openai/gpt-5.5` | medium | 96.5 | 97.4 | +0.9 |

We found that some models, such as Gemma 4 and gpt-oss-20b, over-extend this instruction: they write the tool call into the user-facing message. Doing so tends to cause a user-simulator failure that the tau2-bench paper calls a "conversation-structure rule violation" ([Barres+, ICML26](https://openreview.net/forum?id=OC2z7iSQKa), Appendix E).

The share of conversations doing so falls from 50.0 % to 0.0 % for Gemma 4 and from 7.9 % to 0.0 % for gpt-oss-20b when `none` is specified, and is 0.0 % for GPT-5.5 under either value. The same ablation on the English `inspect_evals/tau2` telecom domain moves Gemma 4 by +8.8 pt, so the effect is markedly larger in the Japanese port.

### Ablation: user-simulator choice

Results of version 2-B. All runs used the official J-tau system instruction verbatim (i.e., `assistant_json_instruction: upstream`), 1 epoch, a message limit of 200, and `--score-on-error`.

| Model | Reasoning | Pass@1 % (user `gpt-5.6-luna`, medium) | Pass@1 % (user `gpt-5.4-mini`, medium) | Pass@1 % (official) |
|---|---|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 36.0 | 36.8 | 32.5 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 30.7 | 41.2 | 36.6 |
| `openai/gpt-5.5` | medium | 96.5 | 96.5 | 85.7 |

Source for the official scores: [日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154), which uses `Qwen3-235B-A22B-Instruct-2507` as its user simulator.

As the table shows, gpt-oss-20b varies by up to ten points from the choice of user simulator alone. This is consistent with previous work on tau2-bench, where the choice of user simulator is known to be worth about nine points (e.g. [Seshadri+, ACL26](https://aclanthology.org/2026.acl-long.2192/)), and we expect the same to apply to J-tau telecom. We speculate that a large part of the deviation from the official scores is attributable to the choice of user simulator.

## Changelog

### [3-A] - 2026-08-19

* Re-synced the task resources with J-tau v0.2.0 (commit `567ab58f`).
* Resolve a device app by its `app_name` as well as by its key in `app_statuses`, and report the `app_name` in the tool responses. The keys are English (`messaging`, `browser`) while the names are Japanese (`メッセージ`, `ブラウザ`), so a user simulator asking in Japanese was previously told the app was not installed.
* Serialize tool responses without escaping non-ASCII characters. Every sample previously received Japanese as `\uXXXX` escapes in tool output.
* A sample whose model API calls still fail after `max_retries` is marked as an error and left unscored. A sample truncated by `message_limit` is still scored on the state it reached.

### [2-B] - 2026-08-03

* Added the `assistant_json_instruction` task parameter. The default reproduces the upstream system instruction.

### [2-A] - 2026-07-30

* Return a validation error message from `set_apn_settings` instead of raising, so that an invalid `apn_name` no longer discards the turn.

### [1-A] - 2026-07-27

* Re-raise message/token/cost limits from the user-simulator loop so that a sample terminates at the limit instead of continuing.
* Ported the Telecom domain from the Inspect Evals implementation of tau2-bench and replaced the task resources with Japanese J-tau telecom data.
* Localized the user-device data-model enum values, agent and user tool descriptions, tool return/error messages, the customer-support system instructions, and the conversation-opening message to Japanese, copied verbatim from J-tau telecom.

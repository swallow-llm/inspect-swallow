# J-tau Telecom: A Japanese Customer-support Agent Benchmark

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
This evaluation ports only the Telecom domain from the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replaces its English dataset with the Japanese [J-tau telecom](https://github.com/sbintuitions/j-tau-bench) dataset published by SB Intuitions [日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154).

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a telecom customer and a customer-support agent in Japanese, and evaluates whether the required actions were performed and the expected final environment state was reached.

## Difference from the default implementation

This implementation differs from the default Inspect Evals τ²-bench implementation as follows:

* The Banking domain is not ported, as J-tau provides no Japanese version of it. See [J-tau Airline](../airline/README.md) and [J-tau Retail](../retail/README.md) for the other two domains.
* The English Telecom tasks, databases, policies, technical-support documents, user-simulator guidelines, tool descriptions and responses are replaced with the corresponding Japanese data from J-tau telecom.
* Enum values in the Telecom data models are adapted to accept the Japanese values used by `db.toml` and `user_db.toml`.
* The default user-simulator message limit is 200.
* Sample limits (message/token/cost) raised inside the user-simulator loop are re-raised.
* `set_apn_settings` returns a validation error message instead of raising, as the J-tau telecom reference implementation and `set_network_mode_preference` already do for invalid input.

The Japanese tasks, policies, databases, user-simulator guidelines, tool descriptions/messages, and system instructions are all copied from [J-tau telecom](https://github.com/sbintuitions/j-tau-bench); no evaluation prompt was newly translated or generated for this port.

## Target Models

This benchmark targets models that can:

1. interact with users in Japanese by following detailed instructions over a multi-turn conversation; and
2. reliably select tools.

## Usage

### Installation

Refer to the package README.

### Default configuration

The default evaluation configuration is:

* User-simulator message limit: 200

### Running evaluations

The model passed with `--model` is evaluated as the customer-support agent.

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.4-mini
```

Use the `user` model role to override the default user-simulator model:

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model <provider>/<agent-model> \
  --model-role user=<provider>/<user-model>
```

Model-specific generation settings can also be supplied through the role configuration:

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model <provider>/<agent-model> \
  --model-role 'user={model: <provider>/<user-model>, reasoning_effort: medium}'
```

You can also import the task as a Python object:

```python
from inspect_ai import eval
from inspect_swallow.j_tau import j_tau_telecom

eval(j_tau_telecom, model="openai/gpt-5.4-mini")
```

## Parameters

### Task configuration

| Parameter | Type | Default | Description |
|---|---|---|---|
| `shuffle` | `bool` | `True` | Shuffle the dataset before evaluation |
| `message_limit` | `int \| None` | `None` (200) | Maximum number of user-simulator loop iterations |
| `tasks_file_override` | `str \| None` | `None` | Load tasks from an alternative JSON or JSON-GZip file |
| `assistant_json_instruction` | `"upstream" \| "tool_arguments" \| "none"` | `"upstream"` | JSON sentence appended to the customer-support agent's system instruction |

`assistant_json_instruction` selects the closing sentence of the customer-support agent's system instruction:

| Value | Sentence |
|---|---|
| `upstream` | 出力は必ず有効なJSONのみを生成するようにしてください。 |
| `tool_arguments` | ツール呼び出しの引数は必ず有効なJSONを生成してください。 |
| `none` | (omitted) |

`upstream` reproduces the J-tau/tau2 telecom system instruction. Under that wording some models write tool calls as JSON in the response body instead of calling tools; the other two values scope the requirement to tool-call arguments or drop it.

Task parameters can be passed with `-T`. For example:

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.4-mini \
  -T message_limit=100
```

The task-level `message_limit` parameter controls the user-simulator loop (e.g., "turns").
Inspect's `--message-limit` option is a separate evaluation-wide limit on the number of messages (e.g., user/assistant utterances, tool calls, and tool results) in each sample.

## Dataset

The runtime dataset is sourced from the Japanese Telecom domain in [sbintuitions/j-tau-bench](https://github.com/sbintuitions/j-tau-bench).
It includes:

* Japanese customer scenarios and evaluation criteria;
* the Telecom agent and user databases;
* the main policy and technical-support manual/workflow; and
* the user-simulator guidelines.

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

We found that some models, such as Gemma 4 and gpt-oss-20b, over-extend this instruction: they write the tool call into the user-facing message. Doing so tends to cause a user-simulator failure that the τ²-bench paper calls a "conversation-structure rule violation" ([Barres+, ICML26](https://openreview.net/forum?id=OC2z7iSQKa), Appendix E).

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

* Re-synced the task resources with J-tau v0.2.0 (commit `567ab58f`), which re-denominated all monetary values from USD to JPY. `db.toml` amounts are multiplied by 150, and the tool messages and data-model field descriptions now read in yen. Scoring is unaffected because the telecom evaluation criteria never reference amounts, but the strings the agent sees have changed.
* Resolve a device app by its `app_name` as well as by its key in `app_statuses`, and report the `app_name` in the tool responses. The keys are English (`messaging`, `browser`) while the names are Japanese (`メッセージ`, `ブラウザ`), so a user simulator asking in Japanese was previously told the app was not installed.
* Localized the `Address` field descriptions and field order to match J-tau.
* Serialize tool responses without escaping non-ASCII characters, as upstream does. Every sample previously received Japanese as `\uXXXX` escapes in tool output.

### [2-B] - 2026-08-03

* Added the `assistant_json_instruction` task parameter. The default reproduces the upstream system instruction.

### [2-A] - 2026-07-30

* Return a validation error message from `set_apn_settings` instead of raising, so that an invalid `apn_name` no longer discards the turn.

### [1-A] - 2026-07-27

* Re-raise message/token/cost limits from the user-simulator loop so that a sample terminates at the limit instead of continuing.
* Ported the Telecom domain from the Inspect Evals implementation of τ²-bench and replaced the task resources with Japanese J-tau telecom data.
* Localized the user-device data-model enum values, agent and user tool descriptions, tool return/error messages, the customer-support system instructions, and the conversation-opening message to Japanese, copied verbatim from J-tau telecom.

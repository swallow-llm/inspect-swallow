# J-tau Telecom: A Japanese Customer-support Agent Benchmark

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
This evaluation ports only the Telecom domain from the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replaces its English dataset with the Japanese [J-tau telecom](https://github.com/sbintuitions/j-tau-bench) dataset published by SB Intuitions [日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154).

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a telecom customer and a customer-support agent in Japanese, and evaluates whether the required actions were performed and the expected final environment state was reached.

## Difference from the default implementation

This implementation differs from the default Inspect Evals τ²-bench implementation as follows:

* Only the Telecom domain is included. The Airline, Retail, and Banking domains are not ported.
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
from inspect_swallow.j_tau_telecom import j_tau_telecom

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

## Changelog

### [2-B] - 2026-08-03

* Added the `assistant_json_instruction` task parameter. The default reproduces the upstream system instruction.

### [2-A] - 2026-07-30

* Return a validation error message from `set_apn_settings` instead of raising, so that an invalid `apn_name` no longer discards the turn.

### [1-A] - 2026-07-27

* Re-raise message/token/cost limits from the user-simulator loop so that a sample terminates at the limit instead of continuing.
* Ported the Telecom domain from the Inspect Evals implementation of τ²-bench and replaced the task resources with Japanese J-tau telecom data.
* Localized the user-device data-model enum values, agent and user tool descriptions, tool return/error messages, the customer-support system instructions, and the conversation-opening message to Japanese, copied verbatim from J-tau telecom.

# J-tau Telecom: A Japanese Customer-support Agent Benchmark

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
This evaluation ports only the Telecom domain from the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replaces its English dataset with the Japanese [J-tau telecom](https://github.com/sbintuitions/j-tau-bench) dataset published by SB Intuitions.

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a telecom customer and a customer-support agent and evaluates whether the required actions were performed and the expected final environment state was reached.

## Difference from the default implementation

This implementation differs from the default Inspect Evals τ²-bench implementation as follows:

* Only the Telecom domain is included. The Airline, Retail, and Banking domains are not ported.
* The English Telecom tasks, databases, policies, technical-support documents, and user-simulator guidelines are replaced with the corresponding Japanese data from J-tau telecom.
* Enum values in the Telecom data models are adapted to accept the Japanese values used by `db.toml` and `user_db.toml`.
* The agent and user tool descriptions, tool return/error messages, the customer-support system instructions, and the conversation-opening message are localized to Japanese, copied verbatim from J-tau telecom.
* All runtime data is stored under `inspect_swallow.j_tau_telecom` and included as package data. The evaluation does not depend on `vendor/j-tau-bench` at runtime.
* By default the user simulator uses the model under evaluation (as in upstream τ²-bench); override it with the `user` model role.
* The default user-simulator message limit is 200.
* No sandbox or web-search tool is used.

The Japanese tasks, policies, databases, user-simulator guidelines, tool descriptions/messages, and system instructions are all copied from J-tau telecom; no evaluation prompt was newly translated or generated for this port.

## Target Models

This benchmark targets models that can:

1. communicate with customers in Japanese;
2. follow a detailed telecom support policy over a multi-turn conversation; and
3. reliably select tools and produce valid tool arguments.

A sandbox and web-browsing capability are not required.

## Usage

### Installation

Refer to the package README.

### Default configuration

The default evaluation configuration is:

* Dataset: J-tau telecom `base` split (114 tasks)
* User model: `openai/gpt-5.4-mini`
* User-model reasoning effort: `medium`
* User-simulator message limit: 200
* Sandbox: disabled
* Web search: disabled
* Number of trials: 1

Because the default user model uses the OpenAI API, define `OPENAI_API_KEY` even when the model under evaluation uses a different provider.

```bash
OPENAI_API_KEY=<openai-api-key>
```

### Running evaluations

The model passed with `--model` is evaluated as the customer-support agent.

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.4-mini
```

For a small smoke test:

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.4-mini \
  --limit 3 \
  --message-limit 10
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

Task parameters can be passed with `-T`. For example:

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5.4-mini \
  -T message_limit=100
```

The task-level `message_limit` parameter controls the user-simulator loop.
Inspect's `--message-limit` option is a separate evaluation-wide limit on the number of messages in each sample.

## Dataset

The runtime dataset is sourced from the Japanese Telecom domain in [sbintuitions/j-tau-bench](https://github.com/sbintuitions/j-tau-bench).
It includes:

* Japanese customer scenarios and evaluation criteria;
* the Telecom agent and user databases;
* the main policy and technical-support manual/workflow; and
* the user-simulator guidelines.

The source `tasks.json` is stored as `tasks.json.gz` to preserve the existing Inspect Evals loading structure and reduce package size.
The task loader selects the 114 task IDs in the `base` split.

## Scoring

A task passes only when both of the following conditions are satisfied:

1. all required agent or user actions included in the task's reward basis were performed; and
2. all assertions about the final agent/user environment state pass.

The final score is binary (`CORRECT` or `INCORRECT`) and is reported using accuracy and standard error.
With the default single trial (`N=1`), this corresponds to the Pass^1 rate used by τ²-bench.

## Evaluation Report

### [1-A] - 2026-07-27

* Ported the Telecom domain from the Inspect Evals implementation of τ²-bench and replaced the English tasks, databases, policies, technical-support documents, and user-simulator guidelines with the Japanese J-tau telecom data. The `base` split contains 114 tasks.
* Updated the Telecom and user-device data-model enum values to accept the Japanese values used by the J-tau databases.
* Localized the agent and user tool descriptions, tool return/error messages, the customer-support system instructions, and the conversation-opening message to Japanese, copied verbatim from J-tau telecom.
* The user simulator uses the model under evaluation by default, matching upstream τ²-bench behavior; override it with the `user` model role.
* The default user-simulator message limit is 200.
* Removed the hard-coded `temperature=0.0` setting so model or provider defaults and explicit model-role settings are respected.
* This is an independent task versioned separately from upstream `inspect_evals/tau2`, not a continuation of its version numbering.

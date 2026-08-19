# J-tau: Japanese Customer-support Agent Benchmarks

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
These evaluations port the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replace its English datasets with the Japanese [J-tau](https://github.com/sbintuitions/j-tau-bench) datasets published by SB Intuitions ([日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154)).

Each domain is a separate task with its own version and README.

| Task ID | Domain | Samples | Scoring | Judge model | User tools |
|---|---|---|---|---|---|
| `inspect_swallow/j_tau_telecom` | [Telecom](telecom/README.md) | 114 | environment assertions + required actions | not used | yes |
| `inspect_swallow/j_tau_airline` | [Airline](airline/README.md) | 50 | database match + communicated info | not used | no |
| `inspect_swallow/j_tau_retail` | [Retail](retail/README.md) | 114 | database match + natural-language assertions | **required** | no |

Telecom is a dual-control domain: the simulated user has its own device tools and the agent has to guide the user through operating them.
Airline and Retail are single-control: only the agent calls tools.

Retail is the one domain whose reward depends on a judge model, because its tasks declare `NL_ASSERTION` in their reward basis. Bind a model to the `grader` role when running it; see the [Retail README](retail/README.md).

## Target Models

These benchmarks target models that can:

1. interact with users in Japanese by following detailed instructions over a multi-turn conversation; and
2. reliably select tools.

## Usage

### Installation

Refer to the package README.

### Running evaluations

The model passed with `--model` is evaluated as the customer-support agent.

```bash
uv run inspect eval inspect_swallow/j_tau_airline \
  --model openai/gpt-5.4-mini
```

Use the `user` model role to override the default user-simulator model, and `grader` to bind the judge model used by Retail:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
  --model <provider>/<agent-model> \
  --model-role user=<provider>/<user-model> \
  --model-role grader=<provider>/<judge-model>
```

Model-specific generation settings can be supplied through the role configuration:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
  --model <provider>/<agent-model> \
  --model-role 'user={model: <provider>/<user-model>, reasoning_effort: medium}' \
  --model-role 'grader={model: <provider>/<judge-model>, reasoning_effort: medium}'
```

You can also import the tasks as Python objects:

```python
from inspect_ai import eval
from inspect_swallow.j_tau import j_tau_airline, j_tau_retail, j_tau_telecom

eval(j_tau_airline, model="openai/gpt-5.4-mini")
```

Reference run configurations are available under `debug/j-tau-{telecom,airline,retail}_*.yaml`.

## Common Parameters

All three tasks accept the same parameters.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `shuffle` | `bool` | `True` | Shuffle the dataset before evaluation |
| `message_limit` | `int \| None` | `None` (200) | Maximum number of user-simulator loop iterations |
| `tasks_file_override` | `str \| None` | `None` | Load tasks from an alternative JSON or JSON-GZip file |
| `assistant_json_instruction` | `"upstream" \| "tool_arguments" \| "none"` | `"upstream"` | JSON sentence appended to the customer-support agent's system instruction |

`assistant_json_instruction` selects the closing sentence of the customer-support agent's system instruction, which is shared by all three domains:

| Value | Sentence |
|---|---|
| `upstream` | 出力は必ず有効なJSONのみを生成するようにしてください。 |
| `tool_arguments` | ツール呼び出しの引数は必ず有効なJSONを生成してください。 |
| `none` | (omitted) |

`upstream` reproduces the J-tau/τ² system instruction. Under that wording some models write tool calls as JSON in the response body instead of calling tools; the other two values scope the requirement to tool-call arguments or drop it. The measured effect is reported in the [Telecom README](telecom/README.md).

The task-level `message_limit` parameter controls the user-simulator loop (e.g., "turns").
Inspect's `--message-limit` option is a separate evaluation-wide limit on the number of messages in each sample.

## Provenance

All Japanese task resources are copied verbatim from [J-tau v0.2.0](https://github.com/sbintuitions/j-tau-bench) (commit `567ab58f`): tasks, databases, policies, user-simulator guidelines, tool descriptions, tool responses, and system instructions.
No evaluation prompt was newly translated or generated for these ports.

J-tau also modifies the content of some Airline and Retail tasks beyond translation (see [TASK_CHANGES.md](https://github.com/sbintuitions/j-tau-bench/blob/main/TASK_CHANGES.md) upstream), so scores are not directly comparable to the English Airline and Retail domains of τ²-bench.

# J-tau: Japanese Customer-support Agent Benchmarks

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
These evaluations port the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replace its English datasets/tools with the Japanese [J-tau](https://github.com/sbintuitions/j-tau-bench) datasets/tools published by SB Intuitions ([日本語エージェントベンチマーク「J-tau telecom」の公開](https://www.sbintuitions.co.jp/blog/entry/2026/06/19/100154)).

Each domain is a separate task with its own version and README.

- `inspect_swallow/j_tau_telecom` — [Telecom](telecom/README.md)
- `inspect_swallow/j_tau_airline` — [Airline](airline/README.md)
- `inspect_swallow/j_tau_retail` — [Retail](retail/README.md)

Telecom is a dual-control domain: the simulated user has its own device tools and the agent has to guide the user through operating them.
Airline and Retail are single-control: only the agent calls tools.

Retail is the one domain whose reward depends on an LLM-as-a-judge (i.e., a grader model), because its solutions are evaluated on both the database state and natural-language assertions about the agent's responses.

## Target Models

These benchmarks target models that can:

1. interact with users in Japanese by following detailed instructions over a multi-turn conversation; and
2. use the given tools reliably.

## Usage

### Installation

Refer to the package README.

### Running evaluations

All three domains share the same task configuration.

The model passed with `--model` is evaluated as the customer-support agent. Use the `user` model role to specify the user-simulator model.

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
--model openai/gpt-5.5 \
--model-role user=openai/gpt-5.6-luna
```

Use the `grader` model role to specify the judge model. This configuration is specific to the Retail domain.

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
--model openai/gpt-5.5 \
--model-role user=openai/gpt-5.6-luna \
--model-role grader=openai/gpt-5.4-mini
```

Model-specific generation settings can be supplied through the role configuration:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
--model openai/gpt-5.5 \
--reasoning-effort medium \
--model-role 'user={model: openai/gpt-5.6-luna, reasoning_effort: medium}' \
--model-role 'grader={model: openai/gpt-5.4-mini, reasoning_effort: medium}'
```

## Common Parameters

All three tasks accept the same parameters.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `shuffle` | `bool` | `True` | Shuffle the dataset before evaluation |
| `message_limit` | `int \| None` | `None` (200) | Maximum number of user-simulator loop iterations |
| `assistant_json_instruction` | `"upstream" \| "tool_arguments" \| "none"` | `"upstream"` | JSON sentence appended to the customer-support agent's system instruction |

The task-level `message_limit` parameter controls the user-simulator loop (e.g., "turns").
Inspect's `--message-limit` option is a separate evaluation-wide limit on the number of messages in each sample.

`assistant_json_instruction` selects the closing sentence of the customer-support agent's system instruction, which is shared by all three domains:

| Value | Sentence |
|---|---|
| `upstream` | 出力は必ず有効なJSONのみを生成するようにしてください。 |
| `tool_arguments` | ツール呼び出しの引数は必ず有効なJSONを生成してください。 |
| `none` | (omitted) |

`upstream` reproduces the J-tau/tau2 system instruction. Under that wording some models write tool calls as JSON in the response body instead of calling tools; the other two values scope the requirement to tool-call arguments or drop it. The measured effect is reported in the [Telecom README](telecom/README.md).

## Provenance

All Japanese task resources are copied verbatim from [J-tau v0.2.0](https://github.com/sbintuitions/j-tau-bench) (commit `567ab58f`): tasks, databases, policies, user-simulator guidelines, tool descriptions, tool responses, and system instructions.
No task resource was newly translated or generated for these ports.

J-tau also modifies the content of some Airline and Retail tasks beyond translation (see [TASK_CHANGES.md](https://github.com/sbintuitions/j-tau-bench/blob/main/TASK_CHANGES.md) upstream), so scores are not directly comparable to the English Airline and Retail domains of tau2-bench.

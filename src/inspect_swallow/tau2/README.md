# Tau2: Customer-support Agent Benchmarks

[tau2-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments where both the agent and the simulated user can interact with tools.
These evaluations port the [Inspect Evals implementation of tau2-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html), take every task resource verbatim from [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench) `v1.0.1`, and add fixes to the tool implementations and more robust handling of inference API errors.

Each domain is a separate task with its own version and README.

- `inspect_swallow/tau2_airline` — [Airline](airline/README.md)
- `inspect_swallow/tau2_retail` — [Retail](retail/README.md)
- `inspect_swallow/tau2_telecom` — [Telecom](telecom/README.md)

Telecom is a dual-control domain: the simulated user has its own device tools and the agent has to guide the user through operating them.
Airline and Retail are single-control: only the agent calls tools.

Retail is the one domain whose reward depends on an LLM-as-a-judge (i.e., a grader model), because its tasks are evaluated on both the database state and natural-language assertions about the agent's responses.

The banking domain added in tau2-bench v1.0.0 is out of scope for these evaluations.

## Target Models

These benchmarks target models that can:

1. interact with users by following detailed instructions over a multi-turn conversation; and
2. use the given tools reliably.

## Usage

### Installation

Refer to the package README.

### Running evaluations

All three domains share the same task configuration.

The model passed with `--model` is evaluated as the customer-support agent. Use the `user` model role to specify the user-simulator model.

```bash
uv run inspect eval inspect_swallow/tau2_telecom \
--model openai/gpt-5.5 \
--model-role user=openai/gpt-5.6-luna
```

Use the `grader` model role to specify the judge model. This role is only used by the Retail domain.

```bash
uv run inspect eval inspect_swallow/tau2_retail \
--model openai/gpt-5.5 \
--model-role user=openai/gpt-5.6-luna \
--model-role grader=openai/gpt-5.4-mini
```

Model-specific generation settings can be supplied through the role configuration:

```bash
uv run inspect eval inspect_swallow/tau2_retail \
--model openai/gpt-5.5 \
--reasoning-effort medium \
--model-role 'user={model: openai/gpt-5.6-luna, reasoning_effort: medium}' \
--model-role 'grader={model: openai/gpt-5.4-mini, reasoning_effort: medium}'
```

## Common Parameters

All three tasks accept the same parameters as `inspect_evals/tau2`.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `shuffle` | `bool` | `True` | Shuffle the dataset before evaluation |
| `message_limit` | `int \| None` | `None` (100) | Maximum number of user-simulator loop iterations |
| `tasks_file_override` | `str \| None` | `None` | Path to an alternative tasks file |

The task-level `message_limit` parameter controls the user-simulator loop (i.e., "turns").
Inspect's `--message-limit` option is a separate evaluation-wide limit on the number of messages in each sample.

## Scoring

Refer to each domain's README.

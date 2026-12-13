# EnterpriseOps-Gym v1.1 (`inspect_swallow/enterpriseops_gym_v1_1`)

[EnterpriseOps-Gym v1.1](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1) ([Malay et al., ICML 2026](https://openreview.net/forum?id=QKy6cKEiEB), v1.0) is a stateful enterprise operations benchmark covering 296 tasks across Customer Service Management (`csm`, 92 tasks), Human Resources (`hr`, 101 tasks), and IT Service Management (`itsm`, 103 tasks). Agents operate live databases through domain MCP tools (89 tools in CSM, 89 in HR, 93 in ITSM) and are scored on final database state via deterministic non-judge SQL verifiers.

Task ID: `inspect_swallow/enterpriseops_gym_v1_1`

## Setup

### Dependencies and Resources

Tasks are downloaded automatically from Harbor Hub (`servicenow-ai-org/enterpriseops-gym-v1-1@1.0.0`).

## Usage

### Running Evaluations

This example uses Daytona and an OpenAI model. Set `--sandbox` and `--model` to match your setup.

```sh
uv run inspect eval inspect_swallow/enterpriseops_gym_v1_1 \
  --sandbox daytona \
  --model openai/gpt-6.1-sol \
  --reasoning-effort medium \
  --max-samples 20 \
  --turn-limit 100 \
  --continue-on-fail \
  --fail-on-error 0.01
```

## Parameters

| Task parameter | Type | Default | Description |
|---|---|---|---|
| `domains` | `Sequence[str] \| str \| None` | `None` (all domains) | Evaluate a subset of `csm` (92 tasks), `hr` (101), and `itsm` (103). Use `-T domains=csm,hr` on the CLI or a YAML list under `task.args`. |
| `compose_extensions` | `dict[str, Any] \| None` | `None` | Override top-level `x-*` Compose settings for the sandbox, such as `x-daytona` for the Daytona sandbox. Unspecified nested keys keep their defaults. |

Set the sandbox with Inspect's `--sandbox` option (or root-level `sandbox` in the run config).

The task defaults to Docker; use `daytona` to reproduce the validation below. Use `--limit` for a quick smoke test. `--max-samples` controls concurrency, not the number of tasks.

### compose_extensions

This example selects CSM and HR and changes only Daytona disk space:

```yaml
task:
  task: inspect_swallow/enterpriseops_gym_v1_1
  args:
    domains: [csm, hr]
    compose_extensions:
      x-daytona:
        resources:
          disk: 5
sandbox: daytona
```

## Defaults and Recommended Settings

The task defaults to `--turn-limit 100`. Its Daytona resource defaults are 1 vCPU, 1 GiB RAM, and 3 GiB disk.

For a full run on Daytona, the following recipe evaluates all domains once. The model is selected separately.

```yaml
task:
  task: inspect_swallow/enterpriseops_gym_v1_1
sandbox: daytona
eval_config:
  epochs: 1
  turn_limit: 100
  max_samples: 20
  score_on_error: false
  continue_on_fail: true
  fail_on_error: 0.01
```

## Scoring

* `accuracy` (primary): Fraction of tasks where all SQL verifiers pass (`1.0` if every verifier passes, else `0.0`). This corresponds to `pass@1` in the official EnterpriseOps-Gym v1.1 release post.
* `verifier_accuracy` (secondary): Macro average of per-task verifier pass rates (`passed / total`).

## Evaluation Report

For task version `1-A`, each model completed all 296 tasks on Daytona with one epoch, a 100-turn limit, and up to 20 concurrent samples. Samples that ended in an evaluation error were not scored.

Official pass@1 values are taken from the [EnterpriseOps-Gym v1.1 results](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1).

| Model | Provider | Reasoning | Samples | Pass@1 (ours, %) | Pass@1 (official, %) | Diff (pt) | Verifier accuracy (%) |
|---|---|---|---:|---:|---:|---:|---:|
| GPT-6.1-Sol | OpenAI | medium | 296 | 86.15 | 85.1 | +1.05 | 94.11 |
| GPT-5.6-Sol | OpenAI | medium | 296 | 80.07 | 79.1 | +0.97 | 93.48 |
| Qwen3.8-27B | vLLM | medium | 296 | 63.18 | 61.5 | +1.68 | 89.09 |
| DeepSeek-V4-Flash-0731 | vLLM | high | 296 | 62.16 | 61.6 | +0.56 | 88.56 |

Pass@1 (ours, %) refers to the `accuracy` above. Verifier accuracy (%) refers to the `verifier_accuracy` above.

## Changelog

### [1-A] - 2026-12-07

- Initial release: EnterpriseOps-Gym v1.1 (`csm`, `hr`, `itsm`; 296 tasks) with single-container MCP sandboxes, host-side ReAct agent (`CompactionEdit`), and deterministic SQL state verification.
- Compared to the [original Harbor implementation](https://hub.harborframework.com/orgs/servicenow-ai-org/datasets/enterpriseops-gym-v1-1), we run only the MCP server container instead of the original four: the agent runs on the Inspect host, and the database is seeded inside that same MCP container per sample.

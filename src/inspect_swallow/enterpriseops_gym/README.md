# EnterpriseOps-Gym v1.1

[EnterpriseOps-Gym v1.1](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1) ([Malay et al., ICML 2026](https://openreview.net/forum?id=QKy6cKEiEB), v1.0) is a stateful enterprise operations benchmark covering 296 tasks across three domains: Customer Service Management (`csm`, 92 tasks), Human Resources (`hr`, 101 tasks), and IT Service Management (`itsm`, 103 tasks). Agents operate live databases through domain-specific MCP tools and are scored on the final database state via deterministic SQL-based verifiers.

Task ID: `inspect_swallow/enterpriseops_gym_v1_1`

## Setup

### Requirements

A sandbox environment such as Docker or Daytona is required.

## Usage

### Running Evaluations

This example uses Daytona and an OpenAI model. Set `--sandbox` and `--model` to match your setup.

```sh
uv run inspect eval inspect_swallow/enterpriseops_gym_v1_1 \
  --sandbox daytona \
  --model openai/gpt-6.1-sol \
  --reasoning-effort medium
```

## Task Parameters

| Task parameter | Type | Default | Description |
|---|---|---|---|
| `domains` | `Sequence[str] \| str \| None` | `None` (all domains) | Evaluate a subset of `csm`, `hr`, and `itsm`. |
| `compose_extensions` | `dict[str, Any] \| None` | `None` | Override top-level `x-*` Compose settings for the sandbox, such as `x-daytona` for the Daytona sandbox. Unspecified nested keys keep their defaults. |

Set the sandbox with Inspect's `--sandbox` option (or root-level `sandbox` in the run config).

### Examples

This example evaluates CSM and HR tasks only:

```yaml
task:
  task: inspect_swallow/enterpriseops_gym_v1_1
  args:
    domains: [csm, hr]
```

The recommended settings using Daytona are shown below. The recommended sandbox resources are 1 vCPU, 1 GiB RAM, and 3 GiB of disk.

```yaml
task:
  task: inspect_swallow/enterpriseops_gym_v1_1
  args:
    compose_extensions:
      x-daytona:
        resources:
          cpu: 1
          memory: 1
          disk: 3
eval_config:
  epochs: 1
  turn_limit: 100
  max_samples: 20
  score_on_error: false
  continue_on_fail: true
  fail_on_error: 0.01

sandbox: daytona
```

## Scoring

* `accuracy` (primary): Fraction of tasks where all SQL verifiers pass (`1.0` if every verifier passes, else `0.0`). This corresponds to `pass@1` in the official EnterpriseOps-Gym v1.1 release post.
* `verifier_accuracy` (secondary): Macro average of per-task verifier pass rates (`passed / total`).

## Evaluation Report

For task version `1-A`, each model completed all 296 tasks on Daytona with one epoch, a 100-turn limit, and up to 20 concurrent samples.

Official pass@1 values are taken from the [EnterpriseOps-Gym v1.1 results](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1).

| Model | Provider | Reasoning | Samples | Pass@1 (ours, %) | Pass@1 (official, %) | Diff (pt) | Verifier accuracy (%) |
|---|---|---|---:|---:|---:|---:|---:|
| GPT-6.1-Sol | OpenAI | medium | 296 | 86.1 | 85.1 | +1.0 | 94.1 |
| GPT-5.6-Sol | OpenAI | medium | 296 | 80.1 | 79.1 | +1.0 | 93.5 |
| Qwen3.8-27B | vLLM | medium | 296 | 63.2 | 61.5 | +1.7 | 89.1 |
| DeepSeek-V4-Flash-0731 | vLLM | high | 296 | 62.2 | 61.6 | +0.6 | 88.6 |

Pass@1 (ours, %) refers to the `accuracy` above. Verifier accuracy (%) refers to the `verifier_accuracy` above.

> [!NOTE]
> We strongly recommend evaluating with Strict Mode disabled (see [Strict Mode](https://docs.vllm.ai/en/latest/features/tool_calling/)). With Strict Mode enabled, side effects of constrained decoding may lead to underestimated performance.  
> Note that Inspect AI (v0.3.294) enables Strict Mode for vLLM and OpenRouter inference providers.

## Changelog

### [1-A] - 2026-12-13

- Initial release: EnterpriseOps-Gym v1.1 with single-container MCP sandboxes, a host-side ReAct agent (`CompactionEdit`), and deterministic SQL state verification.
- Compared to the [original Harbor implementation](https://hub.harborframework.com/orgs/servicenow-ai-org/datasets/enterpriseops-gym-v1-1), we run only the MCP server container instead of the original four: the agent runs on the Inspect host, and the database is seeded inside that same MCP container per sample.

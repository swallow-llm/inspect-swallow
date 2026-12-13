# EnterpriseOps-Gym v1.1 (`inspect_swallow/enterpriseops_gym_v1_1`)

[EnterpriseOps-Gym v1.1](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1) ([Malay et al., ICML 2026](https://openreview.net/forum?id=QKy6cKEiEB), v1.0) is a stateful enterprise operations benchmark covering 296 tasks across Customer Service Management (`csm`, 92 tasks), Human Resources (`hr`, 101 tasks), and IT Service Management (`itsm`, 103 tasks). Agents operate live databases through domain MCP tools (89 tools in CSM, 89 in HR, 93 in ITSM) and are scored on final database state via deterministic non-judge SQL verifiers. Compared to the [original Harbor implementation](https://hub.harborframework.com/orgs/servicenow-ai-org/datasets/enterpriseops-gym-v1-1), we run only the MCP server container instead of the original four: the agent runs on the Inspect host, and the database is seeded inside that same MCP container per sample.

## Setup

### Dependencies and Resources

Tasks are downloaded automatically from Harbor Hub (`servicenow-ai-org/enterpriseops-gym-v1-1@1.0.0`).
Please set model provider keys such as `OPENAI_API_KEY` or `OPENROUTER_API_KEY`, and probably `OPENAI_BASE_URL`.

For containers,
* **Daytona**: Set `DAYTONA_API_KEY`;
* **Local Docker** and other sandboxes are also compatible.

## Usage

### Running Evaluations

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

| Parameter | Type | Default | Description |
|---|---|---|---|
| `domains` | `Sequence[str] \| str \| None` | `None` (all: `csm`, `hr`, `itsm`) | Domain subset to evaluate. CLI examples: `-T domains=csm,hr`, `-T domains=csm`. |
| `compose_extensions` | `dict[str, Any] \| None` | `None` | Top-level `x-*` compose extensions (such as `x-daytona`) deep-merged into each sample's sandbox config. |

Sandbox provider is configured via Inspect's `--sandbox` option (defaults to `docker`). 
Default `--turn-limit` is `100`, with resource (1 vCPU, 1GB RAM, 3GiB disk) defaulted to Daytona's.

## Scoring

* `accuracy` (primary): Fraction of tasks where all SQL verifiers pass (`1.0` if every verifier passes, else `0.0`). This corresponds to `pass@1` in the official EnterpriseOps-Gym v1.1 release post.
* `verifier_accuracy` (secondary): Macro average of per-task verifier pass rates (`passed / total`).

## Changelog

### [1-A] - 2026-12-07

- Initial release: EnterpriseOps-Gym v1.1 (`csm`, `hr`, `itsm`; 296 tasks) with single-container MCP sandboxes, host-side ReAct agent (`CompactionEdit`), and deterministic SQL state verification.

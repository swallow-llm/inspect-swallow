# EnterpriseOps-Gym v1.1 (`inspect_swallow/enterpriseops_gym_v1_1`)

[EnterpriseOps-Gym v1.1](https://huggingface.co/spaces/ServiceNow-AI/enterpriseops-gym-v1.1) (Malay et al., ICML 2026; v1.0 paper: [arXiv:2603.13594](https://arxiv.org/abs/2603.13594)) is a stateful enterprise operations benchmark covering 296 tasks across Customer Service Management (`csm`, 92 tasks), Human Resources (`hr`, 101 tasks), and IT Service Management (`itsm`, 103 tasks). Agents operate live databases through domain MCP tools (89 tools in CSM, 89 in HR, 93 in ITSM) and are scored on final database state via deterministic SQL verifiers (no LLM judge is used).

## Differences from the Harbor Reference Implementation

Compared to the official Harbor package (`servicenow-ai-org/enterpriseops-gym-v1-1@1.0.0`):

* **Single-container sandbox**: Instead of running the 4-container compose stack (`main`, gateway, seed, MCP server), each sample runs only the pinned domain MCP server image (`docker/{csm,hr,itsm}/Dockerfile`, `1 vCPU / 1 GB RAM / 3 GiB disk`). The agent runs on the Inspect host using `react(prompt=None, submit=False)` with `CompactionEdit(threshold=0.9, keep_thinking_turns=1, keep_tool_uses=5, keep_tool_inputs=True)` and communicates with `127.0.0.1:8005` through the Python stdlib relay script `eops_client.py` via `sandbox().exec`.
* **Prompt layout**: `system_prompt` and `user_prompt` from `enterpriseops.json` are passed as separate system and user messages rather than concatenated in a single `instruction.md` user message.
* **MCP-only tools**: Only domain MCP tools are exposed (`max_output=0`, `parallel=False`); no bash tool is provided.

## Setup

### Dependencies and Resources

Tasks are downloaded automatically from the Harbor Hub (`servicenow-ai-org/enterpriseops-gym-v1-1@1.0.0`) via `inspect_swallow._harbor.hub.HubClient`.

* **Daytona**: Set `DAYTONA_API_KEY` (and model provider keys such as `OPENAI_API_KEY` or `OPENROUTER_API_KEY`).
* **Local Docker on macOS (Colima)**:
  ```sh
  brew install colima docker docker-compose
  ```
  Add `/opt/homebrew/lib/docker/cli-plugins` to `cliPluginsExtraDirs` in `~/.docker/config.json`, then start Colima:
  ```sh
  colima start --vm-type vz --vz-rosetta --cpu 4 --memory 8
  ```

## Usage

### Running Evaluations

```sh
# 1-sample sanity test on local Docker (no LLM API key required)
uv run inspect eval inspect_swallow/enterpriseops_gym_v1_1 \
  --sandbox docker \
  -T domains=csm \
  --model mockllm/model \
  --limit 1 \
  --display plain

# Full evaluation on Daytona
uv run inspect eval inspect_swallow/enterpriseops_gym_v1_1 \
  --sandbox daytona \
  --model openai/gpt-5.2 \
  --max-samples 20 \
  --turn-limit 100
```

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `domains` | `Sequence[str] \| str \| None` | `None` (all: `csm`, `hr`, `itsm`) | Domain subset to evaluate. |
| `compose_extensions` | `dict[str, Any] \| None` | `None` | Top-level `x-*` compose extensions (such as `x-daytona`) deep-merged into each sample's sandbox config. |

Sandbox provider is configured via Inspect's `--sandbox` option (defaults to `docker`). Default turn limit is `100` (`--turn-limit` overrides it).

## Scoring

* `accuracy` (primary): Fraction of tasks where all SQL verifiers pass (`1.0` if every verifier passes, else `0.0`). This corresponds to `pass@1` in the official EnterpriseOps-Gym v1.1 release post.
* `verifier_accuracy` (secondary): Macro average of per-task verifier pass rates (`passed / total`).

## Maintenance

```sh
uv run inspect view
uv run inspect sandbox cleanup daytona
colima stop
```

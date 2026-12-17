# DeepSWE v1.1

This eval runs the 113-task [`datacurve/deep-swe-1-1`](https://hub.harborframework.com/datasets/datacurve/deep-swe-1-1/latest) Harbor package on Inspect AI. The package is pinned to the v1.1 dataset digest recorded in `eval.yaml`. Each task supplies its own repository image, instructions, verifier, and resource limits.

## Usage

```bash
uv run inspect eval inspect_swallow/deepswe_v1_1 \
  --model MODEL_ID \
  --sandbox daytona
```

The sandbox provider is chosen with `--sandbox` (default: `docker`). Use `--sample-id` (glob patterns supported) or `--limit` to run a subset.

The default message limit is 750 and the default working limit is 10,800 seconds (3 hours) per sample. Run-level `message_limit` and `working_limit` override them. The message limit is the main cap on a trajectory; the working limit is a safeguard that stops a model that never makes progress, and it is generous so that a slow inference server does not hit it before the message limit. The Harbor tasks request 2 CPUs, 8 GiB of memory, and 20 GiB of disk; these settings are forwarded to the sandbox provider. The task adds the following Daytona defaults because a 20 GiB disk requires an ephemeral sandbox:

```yaml
x-daytona:
  ephemeral: true
  auto_stop_interval: 120
```

Pass `compose_extensions` as a task argument to override either value or add other provider settings. The argument uses top-level Compose extension keys (`x-*`), which are merged into the generated sandbox config.

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `dataset_exclude_task_names` | `list[str] \| None` | `None` | Task names to exclude (glob patterns supported) |
| `override_cpus` | `int \| None` | `None` (task-declared: 2) | CPU count override |
| `override_memory_mb` | `int \| None` | `None` (task-declared: 8192) | Memory override (MB) |
| `compose_extensions` | `dict \| None` | `None` (Daytona defaults above) | Top-level compose extension fields (`x-*` keys), merged into the generated sandbox config |

## Differences from the official evaluation

- The agent uses `python`, `bash_session`, `text_editor`, and `update_plan`, with context compaction. A dummy Git name and email are set before it starts.
- The official agent timeout is 90 minutes. Here the trajectory is capped by a 750-message limit, with a 3-hour working limit as a safeguard. The working limit counts model generation and tool execution time, not waits for retries or rate limits.
- The official verifier starts a fresh container. This eval grades in the agent's container after resetting the repository to its base commit, so ignored files (such as `node_modules`) and changes outside the repository remain during grading.
- Agent-written Go and Python test files that collide with the hidden tests are dropped before grading, and pytest continues past collection errors. This avoids false failures reported by [Epoch AI](https://epoch.ai/benchmarks/deepswe/review).

Only committed changes are graded. Samples whose verifier stops before grading are left unscored.

## Evaluation Report

All 113 tasks were run once per model (N=1) on the `daytona` sandbox with the task-declared 2 vCPU / 8 GB RAM / 20 GB disk.

| Model | Reasoning | Samples | Pass@1 % (ours) | Pass@1 % (official) | Diff (pt) | Pass@1 % (ours, unmodified grading) |
|---|---|---|---|---|---|---|
| `openai/gpt-5.6-luna` | high | 113 | 42.5 | 44 | -1.5 | 43.4 |
| `openai/gpt-6-astra` | high | 113 | 75.2 | 73 | +2.2 | 69.9 |
| `openrouter/anthropic/claude-sonnet-5` | medium | 113 | 45.1 | 40 | +5.1 | 44.2 |
| `openrouter/deepseek/deepseek-v4-pro-0813` | max | 113 | 59.3 | 63 | -3.7 | 58.4 |

* Each model was run once, so the sampling error is larger than the ± of the official scores (±3 to ±6 pt). The `Diff` column is a sanity check rather than a strict comparison.

Official scores are from the [DeepSWE leaderboard](https://deepswe.datacurve.ai/) at the same reasoning effort. They are Pass@1 averaged over repeated runs: according to [Epoch AI](https://epoch.ai/benchmarks/deepswe), each configuration runs the full suite four times, and the leaderboard's pass@4 is kept only in its data export. Our single-run Pass@1 is therefore compared with a four-run mean.

## Changelog

### [1-A] - 2026-12-17

- Initial release: `datacurve/deep-swe-1-1` (113 tasks) on Inspect AI, based on the `cais_swebenchpro` implementation. The solver is the `inspect_evals/swe_bench` agent with an added `update_plan` tool, graded in the agent's container after resetting the repository to its base commit. Agent-written test files that collide with the hidden tests are dropped before grading, and pytest continues past collection errors. Default limits: 750 messages and a 3-hour working limit.

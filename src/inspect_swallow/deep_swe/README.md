# DeepSWE v1.1

DeepSWE [[Huang+, arXiv26](https://arxiv.org/abs/2607.07946)] is a long-horizon software engineering benchmark by [Datacurve](https://deepswe.datacurve.ai/). Its tasks were written from scratch rather than taken from existing issues, which makes them harder to cheat on. The agent implements a change in a repository inside a sandbox, and the committed changes are graded by hidden tests. v1.1 has 113 tasks from 91 repositories in five languages (TypeScript, Go, Python, JavaScript, and Rust).

This eval runs the Harbor implementation [datacurve/deep-swe-1-1](https://hub.harborframework.com/datasets/datacurve/deep-swe-1-1/latest) on Inspect AI. The main difference from the upstream implementation is the grading. [Epoch AI's review](https://epoch.ai/benchmarks/deepswe/review) reported false failures that occur when test files added or edited by the agent collide with the hidden tests. This eval largely prevents them in Go and Python tasks.

## Usage

```bash
uv run inspect eval inspect_swallow/deepswe_v1_1 \
  --model MODEL_ID \
  --sandbox daytona
```

The sandbox provider is chosen with `--sandbox` (default: `docker`).

The default limits per sample are 750 messages and 10,800 seconds (3 hours) of working time. Set `message_limit` and `working_limit` at the run level to override them.

The recommended sandbox resources are 2 CPUs, 8 GiB of memory, and 20 GiB of disk, which every task requests by default. To change them or add other provider settings, pass `compose_extensions` as a task argument. It takes top-level Compose extension keys (`x-*`), which are merged into the generated sandbox config.

```yaml
task:
  task: inspect_swallow/deepswe_v1_1
  args:
    compose_extensions:
      x-daytona:
        ephemeral: true
        resources:
          cpu: 2
          memory: 8
          disk: 20
```

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `dataset_exclude_task_names` | `list[str] \| None` | `None` | Task names to exclude (glob patterns supported) |
| `override_cpus` | `int \| None` | 2 | CPU count override |
| `override_memory_mb` | `int \| None` | 8192 | Memory override (MB) |
| `compose_extensions` | `dict \| None` | `None` | Top-level compose extension fields (`x-*` keys), merged into the generated sandbox config |

## Differences from the official evaluation

- In Go and Python tasks, test files added or edited by the agent are prevented from breaking the hidden tests. In Go tasks, the agent's changes to `_test.go` files in directories that the hidden tests touch are dropped before grading. In Python tasks, the agent's test files whose module name matches a hidden test module or package are dropped, and pytest continues past collection errors. Files changed by the reference solution are never dropped. The score depends only on the hidden tests listed in each task, so dropping the agent's own tests does not change it.
- The agent uses `python`, `bash_session`, `text_editor`, and `update_plan`, with context compaction.
- The official verifier starts a fresh container. This eval grades in the agent's container after resetting the repository to its base commit, so ignored files (such as `node_modules`) and changes outside the repository remain during grading.

## Scoring

The metric is `accuracy`, the fraction of tasks with reward 1. A task gets reward 1 if all of its fail-to-pass tests pass and none of its pass-to-pass tests fail. This corresponds to Pass@1 on the official leaderboard.

Only committed changes are graded. If the verifier fails before grading, the sample raises an error and is left unscored; rerun it with `inspect eval-retry`.

## Evaluation Report

All 113 tasks were run once per model (N=1) on the `daytona` sandbox with the task defaults (2 vCPUs, 8 GiB RAM, 20 GiB disk). Scores are Pass@1 (%).

| Model | Reasoning | Samples | Ours | Official | Diff (pt) |
|---|---|---|---|---|---|
| `openai/gpt-5.6-luna` | high | 113 | 42.5 | 44 | -1.5 |
| `openai/gpt-6-astra` | high | 113 | 75.2 | 73 | +2.2 |
| `openrouter/anthropic/claude-sonnet-5` | medium | 113 | 45.1 | 40 | +5.1 |
| `openrouter/deepseek/deepseek-v4-pro-0813` | max | 113 | 59.3 | 63 | -3.7 |

Official scores are Pass@1 from the [DeepSWE v1.1 leaderboard](https://deepswe.datacurve.ai/) at the same reasoning effort.

Each model was run once, so our sampling error is larger than the run-to-run confidence intervals of the official scores (±3 to ±6 pt). The `Diff` column is therefore a sanity check rather than a strict comparison.

### Ablation: improved grader

To measure the effect of the grader, we graded the same model submissions with both the improved grader (this eval) and the unmodified upstream grader.

| Model | Improved grader | Unmodified grader | Diff (pt) |
|---|---|---|---|
| `openai/gpt-5.6-luna` | 42.9 | 43.8 | -0.9 |
| `openai/gpt-6-astra` | 75.2 | 69.9 | +5.3 |
| `openrouter/anthropic/claude-sonnet-5` | 45.1 | 44.2 | +0.9 |
| `openrouter/deepseek/deepseek-v4-pro-0813` | 59.3 | 58.4 | +0.9 |

The improved grader raised GPT-6-Astra's score by 5 pt by removing false failures.

GPT-5.6-Luna lost one sample under the improved grader because of a transient test failure unrelated to the collision handling.

## Changelog

### [1-A] - 2026-12-17

- Initial release: runs the Harbor implementation [datacurve/deep-swe-1-1](https://hub.harborframework.com/datasets/datacurve/deep-swe-1-1/latest) with an improved grader that reduces false failures.

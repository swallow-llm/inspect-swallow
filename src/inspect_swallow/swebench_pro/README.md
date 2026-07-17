# SWE-bench Pro (cais/swebenchpro)

[SWE-bench Pro](https://arxiv.org/abs/2509.16941) is a long-horizon software engineering benchmark: given a real GitHub issue, the agent modifies the repository checked out inside a sandbox, and the fix is scored by the task's own verifier tests.
This eval runs the [cais/swebenchpro](https://hub.harborframework.com/datasets/cais/swebenchpro/latest) Harbor package — the anti-exploitation edition (git-history isolation + GitHub network blocking) of the original [scaleapi/SWE-bench_Pro-os](https://github.com/scaleapi/SWE-bench_Pro-os) dataset — on Inspect AI.

> [!NOTE]
> Because of the anti-exploitation modifications in cais/swebenchpro, scores are not directly comparable to the public SWE-bench Pro leaderboard. Comparing multiple models on this same scaffold is the intended use.

## Difference from default implementation

Compared to running the package via `inspect_harbor`:

* Solver is the built-in solver of [inspect_evals/swe_bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/swe_bench/), instead of `inspect_harbor`'s `react` agent.
* Context compaction (`CompactionSummary`) is enabled.
* Sandbox resources honor the task's declaration.

## Target Models

Models with long-horizon SWE skills and a context length of at least 128k tokens.

## Usage

### Installation

Refer to the package README.

### Running evaluations

```bash
uv run inspect eval inspect_swallow/cais_swebenchpro \
  --model openai/gpt-5.2-2025-12-11 \
  --limit 20 \
  --max-samples 20 \
  --message-limit 300 \
  --score-on-error
```

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `ref` | `str` | `"latest"` | Harbor package ref to pin (digest, revision number, or tag) |
| `dataset_task_names` | `list[str] \| None` | `None` (all) | Task names to include (glob patterns supported) |
| `dataset_exclude_task_names` | `list[str] \| None` | `None` | Task names to exclude (glob patterns supported) |
| `n_tasks` | `int \| None` | `None` (all 731) | Max number of tasks, applied after name filtering |
| `overwrite_cache` | `bool` | `False` | Force re-download of cached tasks |
| `sandbox_env_name` | `str` | `"docker"` | Sandbox provider |
| `override_cpus` | `int \| None` | `None` (task-declared: 1) | CPU count override |
| `override_memory_mb` | `int \| None` | `None` (task-declared, min 6144) | Memory override (MB) |
| `override_gpus` | `int \| None` | `None` (task-declared: 0) | GPU count override |
| `compose_extensions` | `dict \| None` | `None` | Top-level compose extension fields (`x-*` keys), deep-merged into the generated sandbox config |

> [!NOTE]
> We recommend explicitly specifying the sandbox at the root level of your YAML config:
> ```yaml
> task:
>   task: inspect_swallow/cais_swebenchpro
> ...
> sandbox: daytona
> ```

### compose_extensions

Provider-specific sandbox settings are passed through `compose_extensions`, using exactly the syntax the provider documents for the top level of a compose.yaml (e.g. [`x-daytona` settings](https://meridianlabs-ai.github.io/inspect_sandboxes/daytona.html#configuration) of inspect_sandboxes). Values are deep-merged over the generated config (caller wins; untouched nested keys are preserved). Providers ignore extension keys they don't recognize.

```yaml
# run-config example
task:
  task: inspect_swallow/cais_swebenchpro
  args:
    compose_extensions:
      x-daytona:
        auto_stop_interval: 60   # stop idle sandboxes after 60 min
        resources:
          disk: 30               # override disk (GiB)
  ...
sandbox: daytona
```

## Dataset

The dataset is exactly the same as in the official implementation.
Refer to the [inspect_harbor/cais_swebenchpro](https://meridianlabs-ai.github.io/inspect_harbor/registry/cais_swebenchpro.html) for details.

## Scoring

After the agent submits, the verifier tests are copied into the sandbox and executed; the resulting reward (0/1) is reported with `accuracy` and `stderr` metrics.

## Evaluation Report

TBD

## Changelog

### [1-A] - 2026-07-16

- Initial release: minimal copy of `inspect_harbor` (v0.5.14) task/converters/scorer specialized to cais/swebenchpro, solver from `inspect_evals/swe_bench` (commit 6ddf0254).

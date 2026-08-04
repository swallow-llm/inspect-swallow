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
* The verifier script runs in a non-login shell. `inspect_harbor` uses `bash -l`, whose `/etc/profile` resets the image's `PATH` and hides toolchains in non-standard locations — on SWE-bench Pro this made `go` unresolvable, so every Go task (38% of the dataset) scored 0 even with the gold solution. harbor itself executes the verifier directly, so the non-login shell is the faithful behavior.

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
  --score-on-error \
  -T override_cpus=2 \
  -T override_memory_mb=8192
```

We recommend 2 CPU / 8GB: with the task-declared resources (1 CPU / 4GB), heavy Go verifiers can be OOM-killed and fail spuriously.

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

### Known problematic instances

The reference (gold) solutions of the following 7 instances do not pass their own verifier tests. If you want to exclude them:

```yaml
task:
  task: inspect_swallow/cais_swebenchpro
  args:
    dataset_exclude_task_names:
      - "cais/instance_ansible__ansible-de5858f48dc9e1ce9117034e0d7e76806f420ca8-v1055803c3a812189a1133297f7f5468579283f86"
      - "cais/instance_element-hq__element-web-aec454dd6feeb93000380523cbb0b3681c0275fd-vnan"
      - "cais/instance_future-architect__vuls-bff6b7552370b55ff76d474860eead4ab5de785a-v1151a6325649aaf997cd541ebe533b53fddf1b07"
      - "cais/instance_internetarchive__openlibrary-3f7db6bbbcc7c418b3db72d157c6aed1d45b2ccf-v430f20c722405e462d9ef44dee7d34c41e76fe7a"
      - "cais/instance_internetarchive__openlibrary-8a9d9d323dfcf2a5b4f38d70b1108b030b20ebf3-v13642507b4fc1f8d234172bf8129942da2c2ca26"
      - "cais/instance_internetarchive__openlibrary-de6ae10512f1b5ef585c8341b451bc49c9fd4996-vfa6ff903cb27f336e17654595dd900fa943dcd91"
      - "cais/instance_nodebb__nodebb-00c70ce7b0541cfc94afe567921d7668cdc8f4ac-vnan"
```

## Evaluation Report

Results of version 2-A. All runs used the `daytona` sandbox with 2 vCPU / 8 GB RAM / 10 GB disk.

| Model | Reasoning | Samples | Pass@1 % (ours) | Pass@1 % (official) | Diff (pt) |
|---|---|---|---|---|---|
| `vllm/openai/gpt-oss-120b` | medium | 200 | 25.0 | 16.2 | +8.8 |
| `openrouter/anthropic/claude-sonnet-4.5` | on | 100 | 55.0 | 43.6 | +11.4 |
| `openai/gpt-5.2` | medium | 200 | 52.5 | 55.6 | -3.1 |

Samples are a subset of the full 731-task dataset, so the numbers carry a non-trivial sampling error; combined with the anti-exploitation modifications of cais/swebenchpro, the `Diff` column is a sanity check rather than a strict comparison.

Sources for the official scores:

* gpt-oss-120b, claude-sonnet-4.5: [SWE-bench Pro Public Leaderboard](https://scale.com/leaderboard/swe_bench_pro_public).
* gpt-5.2: the OpenAI GPT-5.2 release announcement. The leaderboard entry appears to be measured with `reasoning_effort: none`, which is why we cite the release article instead.

## Changelog

### [2-A] - 2026-07-18

- Fix: run the verifier in a non-login shell (`bash` instead of `bash -l`). The login shell reset the image `PATH`, so `go` was never found and all Go tasks scored 0 regardless of the patch. Scores from 1-A undercount Go (38% of the dataset) and are not comparable.

### [1-A] - 2026-07-16

- Initial release: minimal copy of `inspect_harbor` (v0.5.14) task/converters/scorer specialized to cais/swebenchpro, solver from `inspect_evals/swe_bench` (commit 6ddf0254).

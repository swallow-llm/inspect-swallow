# SWE-bench Pro (cais/swebenchpro)

[SWE-bench Pro](https://arxiv.org/abs/2509.16941) is a long-horizon software engineering benchmark: given a real GitHub issue, the agent modifies the repository checked out inside a sandbox, and the fix is scored by the task's own verifier tests.
This eval runs the [cais/swebenchpro](https://hub.harborframework.com/datasets/cais/swebenchpro/latest) Harbor package — the anti-exploitation edition (git-history isolation + GitHub network blocking) of the original [scaleapi/SWE-bench_Pro-os](https://github.com/scaleapi/SWE-bench_Pro-os) dataset — on Inspect AI.

## Difference from default implementation

Compared to running the package via `inspect_harbor`:

* Solver is the SWE-agent solver of [inspect_evals/swe_bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/swe_bench/), instead of `inspect_harbor`'s `react` agent.
* Context compaction is fixed to `CompactionSummary` for all models, so that cross-model score differences don't depend on provider-specific compaction mechanisms.
* Sandbox resources honor the task's declaration: the declared disk size (`storage_mb`) is actually applied (upstream silently ignores it, which breaks the verifier on large repos).

> [!NOTE]
> Because of the anti-exploitation modifications in cais/swebenchpro, scores are not directly comparable to the public SWE-bench Pro leaderboard. Comparing multiple models on this same scaffold is the intended use.

## Target Models

Models with basic tool-use skills and a context length of at least 32k tokens (long trajectories are compacted automatically).

## Usage

### Installation

Refer to the package README.

### Running evaluations

```bash
uv run inspect eval inspect_swallow/cais_swebenchpro \
  --model openai/gpt-5.2 \
  --limit 20 \
  --max-samples 20 \
  --message-limit 300
```

`--message-limit 300` is the recommended setting (the observed maximum is ~205 messages per sample).

You can also import the task as a normal Python object:

```python
from inspect_ai import eval
from inspect_swallow.swebench_pro import cais_swebenchpro

eval(cais_swebenchpro(n_tasks=20), model="openai/gpt-5.2", message_limit=300)
```

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `ref` | `str` | `"latest"` | Harbor package ref to pin (digest, revision number, or tag) |
| `dataset_task_names` | `list[str] \| None` | `None` (all) | Task names to include (glob patterns supported) |
| `dataset_exclude_task_names` | `list[str] \| None` | `None` | Task names to exclude (glob patterns supported) |
| `n_tasks` | `int \| None` | `None` (all 731) | Max number of tasks, applied after name filtering |
| `overwrite_cache` | `bool` | `False` | Force re-download of cached tasks |
| `sandbox_env_name` | `str` | `"docker"` | Sandbox provider (e.g. `daytona`, `modal`, `k8s`) |
| `override_cpus` | `int \| None` | `None` (task-declared: 1) | CPU count override |
| `override_memory_mb` | `int \| None` | `None` (task-declared, min 6144) | Memory override (MB) |
| `override_gpus` | `int \| None` | `None` (task-declared: 0) | GPU count override |
| `compose_extensions` | `dict \| None` | `None` | Top-level compose extension fields (`x-*` keys), deep-merged into the generated sandbox config |

Example — run a single specific task:

```bash
uv run inspect eval inspect_swallow/cais_swebenchpro \
  --model openai/gpt-5.2 \
  -T 'dataset_task_names=["cais/instance_gravitational__teleport-*"]'
```

### compose_extensions

Provider-specific sandbox settings are passed through `compose_extensions`, using exactly the syntax the provider documents for the top level of a compose.yaml (e.g. [`x-daytona` settings](https://meridianlabs-ai.github.io/inspect_sandboxes/daytona.html#configuration) of inspect_sandboxes). Values are deep-merged over the generated config (caller wins; untouched nested keys are preserved). Providers ignore extension keys they don't recognize.

```yaml
# run-config example
task:
  task: inspect_swallow/cais_swebenchpro
  args:
    sandbox_env_name: daytona
    compose_extensions:
      x-daytona:
        auto_stop_interval: 60   # stop idle sandboxes after 60 min
        resources:
          disk: 30               # override disk (GiB); generated cpu/memory are preserved
```

## Dataset

|  |  |
|----|----|
| Harbor registry | [cais/swebenchpro](https://hub.harborframework.com/datasets/cais/swebenchpro/latest) |
| Inspect task | `inspect_swallow/cais_swebenchpro` |
| Latest digest (2026-07-16) | sha256:0684038ce8eae92d435a27307d1c5843e291152898f429af130062e8df110768 |
| Samples | 731 |
| Paper | [arxiv:2509.16941](https://arxiv.org/abs/2509.16941) |
| Source | <https://github.com/scaleapi/SWE-bench_Pro-os> |

Tasks are downloaded from the Harbor hub and cached automatically on first run (pin a specific revision with the `ref` task arg). Each task ships a Dockerfile, an issue statement, and verifier tests. All tasks declare identical resources (1 CPU / 4GB RAM / 10GB disk).

## Scoring

After the agent submits, the verifier tests are copied into the sandbox and executed; the resulting reward (0/1) is reported with `accuracy` and `stderr` metrics.

## Evaluation Report

Verification run (2026-07-16, `openai/gpt-5.2`, first 20 tasks, 1 epoch): **6/20 solved**, no harness-caused failures (0 sample errors, 0 `bash_session`/`python` tool errors), max 205 messages per sample. Includes Alpine-based images (musl), which the solver's tool support handles natively.

## Changelog

### [1-A] - 2026-07-16

- Initial release: minimal copy of `inspect_harbor` (v0.5.14) task/converters/scorer specialized to cais/swebenchpro, solver from `inspect_evals/swe_bench` (commit 6ddf0254) with `CompactionSummary`, sandbox disk-size forwarding (via the [inspect-sandboxes swallow fork](https://github.com/swallow-llm/inspect-sandboxes-swallow)).

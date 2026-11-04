# DeepSWE v1.1

This eval runs the 113-task [`datacurve/deep-swe-1-1`](https://hub.harborframework.com/datasets/datacurve/deep-swe-1-1/latest) Harbor package on Inspect AI. The default `ref` is pinned to the v1.1 dataset digest recorded in `eval.yaml`. Each task supplies its own repository image, instructions, verifier, and resource limits.

## Usage

```bash
uv run inspect eval inspect_swallow/deepswe_v1_1 \
  --model MODEL_ID \
  --sandbox daytona
```

The default working limit is 5,400 seconds (90 minutes) per sample. A run-level `working_limit` overrides it. No message limit is set by the task. The Harbor tasks request 2 CPUs, 8 GiB of memory, and 20 GiB of disk; these settings are forwarded to the sandbox provider. The task adds the following Daytona defaults because a 20 GiB disk requires an ephemeral sandbox:

```yaml
x-daytona:
  ephemeral: true
  auto_stop_interval: 120
```

Pass `compose_extensions` as a task argument to override either value or add other provider settings. The argument uses top-level Compose extension keys (`x-*`), which are merged into the generated sandbox config. The `ref`, name filters, `n_tasks`, `overwrite_cache`, `sandbox_env_name`, and resource overrides have the same purpose as in `cais_swebenchpro`.

## Differences from the official evaluation

- The agent uses `python`, `bash_session`, `text_editor`, and `update_plan`, with context compaction. Before the agent starts, the sandbox gets a dummy global Git name and email so it can commit its work.
- The task uses Inspect AI's working-time limit, which counts model generation and tool execution but excludes waits for retries or shared resources.
- The official verifier starts a separate container. This eval runs collection and verification in the agent's container, resetting the repository to its base commit between them. Ignored files and changes outside the repository can remain present during verification.
- The Harbor package blocks network access during both the agent and verifier phases. The generated sandbox configuration sets `network_mode: none`.

DeepSWE grades a `model.patch` made from the Git diff between the base commit and `HEAD`. Commit every intended change before submitting; uncommitted changes are absent from that patch. The scorer currently runs the package's verifier without the planned fixes for false failures caused by agent-authored tests. Those scoring changes are a separate implementation step.

The host needs network access to download the Harbor package on first use. `requires_internet: false` in `eval.yaml` describes the task sandbox after it starts.

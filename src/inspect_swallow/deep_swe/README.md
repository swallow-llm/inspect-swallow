# DeepSWE v1.1

This eval runs the 113-task [`datacurve/deep-swe-1-1`](https://hub.harborframework.com/datasets/datacurve/deep-swe-1-1/latest) Harbor package on Inspect AI. The default `ref` is pinned to the v1.1 dataset digest recorded in `eval.yaml`. Each task supplies its own repository image, instructions, verifier, and resource limits.

## Usage

```bash
uv run inspect eval inspect_swallow/deepswe_v1_1 \
  --model MODEL_ID \
  --sandbox daytona
```

The default message limit is 750 and the default working limit is 10,800 seconds (3 hours) per sample. Run-level `message_limit` and `working_limit` override them. The message limit is the main cap on a trajectory; the working limit is a safeguard that stops a model that never makes progress, and it is generous so that a slow inference server does not hit it before the message limit. The Harbor tasks request 2 CPUs, 8 GiB of memory, and 20 GiB of disk; these settings are forwarded to the sandbox provider. The task adds the following Daytona defaults because a 20 GiB disk requires an ephemeral sandbox:

```yaml
x-daytona:
  ephemeral: true
  auto_stop_interval: 120
```

Pass `compose_extensions` as a task argument to override either value or add other provider settings. The argument uses top-level Compose extension keys (`x-*`), which are merged into the generated sandbox config. The `ref`, name filters, `n_tasks`, `overwrite_cache`, `sandbox_env_name`, and resource overrides have the same purpose as in `cais_swebenchpro`.

## Differences from the official evaluation

- The agent uses `python`, `bash_session`, `text_editor`, and `update_plan`, with context compaction. A dummy Git name and email are set before it starts.
- The official agent timeout is 90 minutes. Here the trajectory is capped by a 750-message limit, with a 3-hour working limit as a safeguard. The working limit counts model generation and tool execution time, not waits for retries or rate limits.
- The official verifier starts a fresh container. This eval grades in the agent's container after resetting the repository to its base commit, so ignored files (such as `node_modules`) and changes outside the repository remain during grading.
- Agent-written Go and Python test files that collide with the hidden tests are dropped before grading, and pytest continues past collection errors. This avoids false failures reported by [Epoch AI](https://epoch.ai/benchmarks/deepswe/review).

Only committed changes are graded. Samples whose verifier stops before grading are left unscored.

# J-tau Telecom

J-tau Telecom is derived from the telecom domain of the [Tau2 benchmark](https://arxiv.org/abs/2506.07982). This initial port preserves the Inspect Evals telecom task as the base for subsequent customization.

## Usage

```bash
uv run inspect eval inspect_swallow/j_tau_telecom \
  --model openai/gpt-5-nano \
  --limit 3 \
  --message-limit 10
```

The evaluation uses the selected model both as the customer-support agent and as the simulated user. No sandbox is required.

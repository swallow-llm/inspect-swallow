# J-tau Retail: A Japanese Customer-support Agent Benchmark

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Retail domain from the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replaces its English dataset with the Japanese [J-tau retail](https://github.com/sbintuitions/j-tau-bench) dataset published by SB Intuitions.

The benchmark contains 114 tasks from the `base` split.
Each task simulates a conversation between a retail customer and a customer-support agent in Japanese, and evaluates whether the order database reached the expected state and whether the agent's conversation satisfies the task's natural-language assertions.

Retail is a single-control domain: only the agent calls tools. See the [J-tau overview](../README.md) for shared usage and parameters.

## Difference from the default implementation

* The English Retail tasks, database, policy, tool descriptions and tool responses are replaced with the corresponding Japanese data from J-tau retail.
* `Literal` values in the Retail data model are adapted to the Japanese values used by `db.json` — for example `処理済み`/`保留中`/`配達済み`/`キャンセル済み` for order status, `不要になった`/`間違えて注文した` for cancel reason, and `クレジットカード`/`PayPal`/`ギフトカード` for payment source. `transaction_type` keeps its `payment`/`refund` values, as upstream does.
* `address2` is optional, following J-tau.
* Tool responses are serialized without escaping non-ASCII characters, so Japanese product names and statuses reach the agent as-is.
* **`get_item_details` is restored.** The tool exists in upstream τ²-bench (`@is_tool(ToolType.READ)`) and in J-tau retail, but is absent from the Inspect Evals port. Without it the agent cannot look up item inventory, and the gold trajectory of task 21 cannot be replayed when building the expected database.
* **Tool error messages remain in English.** J-tau leaves all 33 `raise` messages in `retail_ja/tools.py` untranslated, and these reach the agent as tool output. This port follows J-tau rather than introducing translations of its own.
* The default user-simulator message limit is 200.
* **Scoring differs from the Inspect Evals Retail implementation** — see [Scoring](#scoring).

## Target Models

Refer to the [J-tau overview](../README.md).

## Usage

A judge model is **required**. Bind it to the `grader` role:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
  --model <provider>/<agent-model> \
  --model-role user=<provider>/<user-model> \
  --model-role grader=<provider>/<judge-model>
```

If the `grader` role is not bound, Inspect falls back to the model being evaluated, which means the agent grades its own conversation. Always bind it explicitly.

Generation settings for the judge are passed through the role configuration:

```bash
uv run inspect eval inspect_swallow/j_tau_retail \
  --model <provider>/<agent-model> \
  --model-role 'grader={model: openai/gpt-5.4-mini, reasoning_effort: medium}'
```

A reference run configuration is available at `debug/j-tau-retail_gpt-5.5.yaml`.

## Dataset

The runtime dataset is sourced from the Japanese Retail domain in [sbintuitions/j-tau-bench](https://github.com/sbintuitions/j-tau-bench). It includes:

* `tasks.json.gz` — 114 tasks of the `base` split (out of `train` 74 / `test` 40)
* `db.json.gz` — 50 products, 499 users, 1,000 orders
* `policy.txt` — the retail agent policy
* `split_tasks.json` — the split definitions

## Scoring

A task is correct when both scorers pass:

* `db_match` — the retail database after the conversation matches the state produced by replaying the task's gold actions
* `nl_assertions_judge` — a judge model grades each of the task's `nl_assertions` individually; the task passes only when all of them are met

This matches the `reward_basis` declared by the J-tau retail tasks: `[DB, NL_ASSERTION]` for 112 of 114 tasks, and `[DB]` for the remaining two.

The judge is invoked only for the 40 tasks that actually carry assertions. The other 74 pass without a model call, which is how upstream τ²-bench gates the evaluator.

### Difference from the Inspect Evals Retail implementation

The Inspect Evals Retail scorer is `db_match` + `score_communicated_info`, with no judge. That is not an omission on their part: it reproduces the reward defined by the τ-bench and τ²-bench papers, and it matches the task data they ship, which predates the reward-basis change.

The reward basis of Retail changed later. In the τ²-bench release (June 2025) the Retail tasks carried no `reward_basis` key at all and fell back to the default `[DB, COMMUNICATE]`. τ³-bench 1.0.0 (March 2026) set it explicitly to `[DB, NL_ASSERTION]`, expanded `nl_assertions` from 8 to 40 tasks, and dropped `communicate_info` from the reward. J-tau v0.2.0 inherits that τ³-era data.

This port therefore follows the data it ships: `nl_assertions` are scored and `communicate_info` is not. Consequences to keep in mind when comparing numbers:

* Scores are **not** comparable to `inspect_evals/tau2_retail`, nor to the Retail numbers in the τ-bench and τ²-bench papers.
* Scores depend on the judge model. J-tau's own default judge is `gpt-oss-120b` served locally; a different judge will shift results.
* The judge prompt is not a verbatim copy of the upstream one. The grading instructions are ported, but the response-format instructions are replaced by a schema-validated tool call, and the assertions are passed as a bulleted list rather than a Python list repr.

## Evaluation Report

Results of version 1-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), the `grader` model role `openai/gpt-5.4-mini` (reasoning medium), `assistant_json_instruction: none`, 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 114 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 78.1 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 58.8 |
| `openai/gpt-5.5` | medium | 83.3 |

These numbers are specific to the judge model above. J-tau defaults to `gpt-oss-120b` for the NL-assertion judge, so a run with the official judge would not be directly comparable — see [Scoring](#scoring). J-tau has not published Retail scores of its own, and the τ²-bench English Retail scores are not comparable either, both because J-tau changed the task content and because upstream τ² scored `communicate_info` instead of the NL assertions.

## Changelog

### [1-A] - 2026-08-19

* Ported the Retail domain from the Inspect Evals implementation of τ²-bench and replaced the task resources with the Japanese J-tau retail data of J-tau v0.2.0 (commit `567ab58f`).
* Localized the data-model `Literal` values, tool descriptions and tool responses to Japanese, copied verbatim from J-tau retail. Tool error messages are left in English, as J-tau does.
* Restored the `get_item_details` tool, which is present upstream and in J-tau but missing from the Inspect Evals port.
* Added `nl_assertions_judge` and scored `[DB, NL_ASSERTION]` as declared by the task data, instead of the `[DB, COMMUNICATE]` scoring used by the Inspect Evals implementation.

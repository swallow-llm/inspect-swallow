# J-tau Airline: A Japanese Customer-support Agent Benchmark

[τ²-bench](https://arxiv.org/abs/2506.07982) is a benchmark for evaluating conversational agents in realistic customer-service environments.
This evaluation ports the Airline domain from the [Inspect Evals implementation of τ²-bench](https://ukgovernmentbeis.github.io/inspect_evals/evals/tau2/index.html) and replaces its English dataset with the Japanese [J-tau airline](https://github.com/sbintuitions/j-tau-bench) dataset published by SB Intuitions.

The benchmark contains 50 tasks from the `base` split.
Each task simulates a conversation between an airline customer and a customer-support agent in Japanese, and evaluates whether the reservation database reached the expected state and whether the required information was communicated to the user.

Airline is a single-control domain: only the agent calls tools. See the [J-tau overview](../README.md) for shared usage and parameters.

## Difference from the default implementation

* The English Airline tasks, database, policy, tool descriptions and tool responses are replaced with the corresponding Japanese data from J-tau airline.
* `Literal` values in the Airline data model are adapted to the Japanese values used by `db.json` — for example `往復`/`片道` for flight type, `ビジネス`/`エコノミー`/`ベーシックエコノミー` for cabin class, and `ゴールド会員`/`シルバー会員`/`一般会員` for membership level. `insurance` keeps its `yes`/`no` values, as upstream does.
* Flight time fields are renamed from `_est` to `_jst` (e.g. `scheduled_departure_time_jst`), following the J-tau data.
* **The airport list, the insurance fee and the baggage fee are localized.** `list_all_airports` returns the twenty Japanese airports that appear in `db.json` (`HND`/`NRT`/`ITM`/…), and `book_reservation` and `update_reservation_baggages` charge 4,500円 per insured passenger and 7,500円 per extra bag, matching the amounts the Japanese policy quotes. The Inspect Evals port carries the US airport list and the USD amounts of upstream τ²-bench.
* **Tool error messages are copied verbatim from J-tau, which leaves most of them in English.** Sixteen of the eighteen `raise` messages in `airline_ja/tools.py` are untranslated; the two in `_payment_for_update` are Japanese. These reach the agent as tool output, so this port follows J-tau rather than introducing translations of its own.
* The default user-simulator message limit is 200.

Scoring is identical to the Inspect Evals Airline implementation; the difference is the dataset.

## Target Models

Refer to the [J-tau overview](../README.md).

## Usage

```bash
uv run inspect eval inspect_swallow/j_tau_airline \
  --model <provider>/<agent-model> \
  --model-role user=<provider>/<user-model>
```

No judge model is required. See the [J-tau overview](../README.md) for the full parameter list and for binding the `user` role.

A reference run configuration is available at `debug/j-tau-airline_gpt-5.5.yaml`.

## Dataset

The runtime dataset is sourced from the Japanese Airline domain in [sbintuitions/j-tau-bench](https://github.com/sbintuitions/j-tau-bench). It includes:

* `tasks.json.gz` — 50 tasks of the `base` split (out of `train` 30 / `test` 20)
* `db.json.gz` — 300 flights (9,000 flight instances), 500 users, 2,000 reservations
* `policy.txt` — the airline agent policy
* `split_tasks.json` — the split definitions

## Scoring

A task is correct when both scorers pass:

* `db_match` — the flight database after the conversation matches the state produced by replaying the task's gold actions
* `score_communicated_info` — every `communicate_info` string appears in the agent's messages, using the same substring match as upstream τ²-bench

This matches the `reward_basis` declared by all 50 tasks, which is `[DB, COMMUNICATE]`.

All 50 tasks also carry `nl_assertions`, but `NL_ASSERTION` is not in their reward basis, so those assertions are **not** scored and no judge model is used. This is the same behaviour as upstream τ²-bench and τ³-bench.

## Evaluation Report

Results of version 1-A. All runs used the `user` model role `openai/gpt-5.6-luna` (reasoning medium), `assistant_json_instruction: none`, 1 epoch, a message limit of 200, and `--score-on-error`. Every run completed all 50 samples with no sample errors and no run hitting the message limit.

| Model | Reasoning | Pass@1 % |
|---|---|---|
| `openrouter/gemma-4-31b-it` (bf16) | medium | 80.0 |
| `openrouter/openai/gpt-oss-20b` (Amazon Bedrock) | high | 50.0 |
| `openai/gpt-5.5` | medium | 90.0 |

Two caveats on reading these numbers. The Airline split has only 50 samples, so the standard error is 4.3 to 7.1 points and differences of a few points are not meaningful. And J-tau has not published Airline scores of its own, so unlike the Telecom domain there is no official baseline to compare against; the τ²-bench English Airline scores are not comparable either, because J-tau changed the task content (see [Provenance](../README.md#provenance)).

Every failure came from `db_match`. The `communicate_info` check never rejected a run that `db_match` had accepted, which is expected given only 6 of the 50 tasks carry a non-empty `communicate_info`.

## Changelog

### [1-A] - 2026-08-19

* Ported the Airline domain from the Inspect Evals implementation of τ²-bench and replaced the task resources with the Japanese J-tau airline data of J-tau v0.2.0 (commit `567ab58f`).
* Localized the data-model `Literal` values, tool descriptions and tool responses to Japanese, copied verbatim from J-tau airline. Tool error messages are copied verbatim too, which leaves sixteen of the eighteen in English, as J-tau does.
* Localized the named entities and monetary amounts that the tool code carries rather than reads from the database: the `list_all_airports` result and the insurance and extra-baggage fees.
* Renamed the flight time fields from `_est` to `_jst` to match the J-tau data.

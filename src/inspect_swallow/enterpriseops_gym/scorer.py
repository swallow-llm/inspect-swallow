"""SQL state verifier scorer for EnterpriseOps-Gym v1.1."""

from typing import Any

from inspect_ai.scorer import Metric, Score, Scorer, Target, metric, scorer
from inspect_ai.solver import TaskState

from inspect_swallow.enterpriseops_gym.environment import (
    STORE_DB_ID_KEY,
    STORE_INIT_OK_KEY,
    run_relay,
)
from inspect_swallow.utils import mean_of


def _extract_value(result: Any) -> Any:
    if isinstance(result, dict):
        for key in ("data", "rows", "result"):
            if key in result:
                return _extract_value(result[key])
        if len(result) == 1:
            return next(iter(result.values()))
    if isinstance(result, list) and len(result) == 1:
        return _extract_value(result[0])
    return result


def _compare(actual: Any, expected: Any, comparison: str) -> bool:
    if comparison == "equals":
        return actual == expected
    if comparison == "greater_than":
        return actual > expected
    if comparison == "less_than":
        return actual < expected
    if comparison == "contains":
        return expected in str(actual)
    raise ValueError(f"Unknown comparison type: {comparison}")

@metric
def accuracy() -> Metric:
    return mean_of("accuracy")

@metric
def verifier_accuracy() -> Metric:
    return mean_of("verifier_accuracy")

@scorer(metrics=[accuracy(), verifier_accuracy()])
def enterpriseops_scorer() -> Scorer:
    """Evaluate final database state via SQL verifiers matching official verify.py.

    Usage:
        Task(dataset=..., solver=..., scorer=enterpriseops_scorer())

    Returns:
        Inspect Scorer reporting accuracy (all verifiers pass) and verifier_accuracy (macro pass rate).
    """

    async def score(state: TaskState, target: Target) -> Score:
        del target
        if not state.store.get(STORE_INIT_OK_KEY):
            raise RuntimeError("Cannot score sample because environment initialization did not complete.")

        database_id = state.store.get(STORE_DB_ID_KEY)
        if not database_id:
            raise RuntimeError("Missing database_id in TaskState.store.")

        verifiers = state.metadata["verifiers"]
        mcp_server_name = state.metadata.get("mcp_server_name")
        headers = {"x-database-id": database_id}

        results: dict[str, dict[str, Any]] = {}
        for index, verifier in enumerate(verifiers):
            name = verifier.get("name") or f"verifier_{index + 1}"
            if verifier.get("gym_name") and mcp_server_name and verifier["gym_name"] != mcp_server_name:
                continue
            kind = verifier.get("verifier_type")
            config = verifier.get("validation_config") or {}

            if kind != "database_state":
                # results[name] = {"passed": False, "error": f"Unsupported verifier type: {kind}"}
                # continue
                # TODO: Check whether we do a passed False or raise the error
                raise NotImplementedError(f"Unsupported verifier type: {kind}")

            query = config.get("query")
            if not query:
                results[name] = {"passed": False, "error": "No SQL query provided"}
                continue
                # TODO: raise NotImplementedError?

            resp = await run_relay({"op": "sql", "query": query, "headers": headers, "timeout": 60}, timeout=60)
            if resp.get("status", 0) >= 400 or resp.get("data") is None:
                results[name] = {
                    "passed": False,
                    "error": f"SQL query failed (HTTP {resp.get('status')}): {(resp.get('raw') or '')[:300]}",
                }
                continue
                # TODO: raise NotImplementedError?

            actual = _extract_value(resp["data"])
            expected = config.get("expected_value")
            comparison = config.get("comparison_type", "equals")
            try:
                passed_flag = bool(_compare(actual, expected, comparison))
                details = f"Comparison {comparison}: {actual} vs {expected}"
            except Exception as exc:
                passed_flag = False
                details = f"Comparison error: {exc}"

            results[name] = {
                "passed": passed_flag,
                "expected": expected,
                "actual": actual,
                "comparison_type": comparison,
                "details": details,
            }

        if not results:
            raise RuntimeError(f"No verifiers executed for sample '{state.sample_id}'.")

        passed = sum(1 for r in results.values() if r["passed"])
        total = len(results)
        pass_rate = passed / total
        overall_success = all(r["passed"] for r in results.values())

        lines = [
            f"{'PASS' if r['passed'] else 'FAIL'}: {name}" + (f": {r['error']}" if r.get("error") else "")
            for name, r in results.items()
        ]
        return Score(
            value={
                "accuracy": 1.0 if overall_success else 0.0,
                "verifier_accuracy": pass_rate,
            },
            answer="PASS" if overall_success else "FAIL",
            explanation="\n".join(lines),
            metadata={
                "overall_success": overall_success,
                "verifier_pass_rate": pass_rate,
                "passed": passed,
                "failed": total - passed,
                "results": results,
            },
        )

    return score

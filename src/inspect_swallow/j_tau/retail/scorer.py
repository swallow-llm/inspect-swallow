from inspect_ai.scorer import (
    Scorer,
    accuracy,
    multi_scorer,
    scorer,
    stderr,
)

from inspect_swallow.j_tau.common.scorer import (
    complete_if_all_complete,
    db_match,
    nl_assertions_judge,
)


@scorer(metrics=[accuracy(), stderr()])
def retail_scorer() -> Scorer:
    """Scores the DB state and the task's natural-language assertions.

    This matches the `reward_basis` declared by the J-tau retail tasks, which is
    `[DB, NL_ASSERTION]` for 112 of 114 tasks and `[DB]` for the remaining two.
    `communicate_info` is present on 36 tasks but is not part of the reward
    basis, so it is not scored.
    """
    return multi_scorer(
        scorers=[
            db_match(domain="retail"),
            nl_assertions_judge(),
        ],
        reducer=complete_if_all_complete,
    )

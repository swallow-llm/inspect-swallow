from inspect_ai.scorer import (
    Score,
    Scorer,
    Target,
    accuracy,
    multi_scorer,
    scorer,
    stderr,
)
from inspect_ai.solver import TaskState

from inspect_swallow.j_tau.common.scorer import (
    complete_if_all_complete,
    db_match,
    nl_assertions_judge,
    refuse_if_sample_errored,
)


@scorer(metrics=[accuracy(), stderr()])
def retail_scorer() -> Scorer:
    """Scores the DB state and the task's natural-language assertions.

    This matches the `reward_basis` declared by the J-tau retail tasks, which is
    `[DB, NL_ASSERTION]` for 112 of 114 tasks and `[DB]` for the remaining two.
    `communicate_info` is present on 36 tasks but is not part of the reward
    basis, so it is not scored.
    """
    graded = multi_scorer(
        scorers=[
            db_match(domain="retail"),
            nl_assertions_judge(),
        ],
        reducer=complete_if_all_complete,
    )

    async def score(state: TaskState, target: Target) -> Score:
        refuse_if_sample_errored()
        return await graded(state, target)

    return score

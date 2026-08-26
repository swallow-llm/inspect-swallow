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
    refuse_if_sample_errored,
    score_communicated_info,
)


@scorer(metrics=[accuracy(), stderr()])
def airline_scorer() -> Scorer:
    """Scores the DB state and the information communicated to the user.

    This matches the `reward_basis` declared by every J-tau airline task, which
    is `[DB, COMMUNICATE]`. The `nl_assertions` present on all 50 tasks are not
    part of the reward basis and are therefore not scored, exactly as upstream.
    """
    graded = multi_scorer(
        scorers=[
            db_match(domain="airline"),
            score_communicated_info(),
        ],
        reducer=complete_if_all_complete,
    )

    async def score(state: TaskState, target: Target) -> Score:
        refuse_if_sample_errored()
        return await graded(state, target)

    return score

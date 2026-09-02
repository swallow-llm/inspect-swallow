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

from inspect_swallow.tau2.common.scorer import (
    complete_if_all_complete,
    db_match,
    nl_assertions_judge,
    refuse_if_sample_errored,
    score_communicated_info,
)


@scorer(metrics=[accuracy(), stderr()])
def airline_scorer() -> Scorer:
    graded = multi_scorer(
        scorers=[
            db_match(domain="airline"),
            score_communicated_info(),
            nl_assertions_judge(),
        ],
        reducer=complete_if_all_complete,
    )

    async def score(state: TaskState, target: Target) -> Score:
        refuse_if_sample_errored()
        return await graded(state, target)

    return score

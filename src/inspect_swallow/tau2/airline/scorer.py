from inspect_ai.scorer import (
    Scorer,
    accuracy,
    multi_scorer,
    scorer,
    stderr,
)

from inspect_swallow.tau2.common.scorer import (
    complete_if_all_complete,
    db_match,
    nl_assertions_judge,
    score_communicated_info,
)


@scorer(metrics=[accuracy(), stderr()])
def airline_scorer() -> Scorer:
    return multi_scorer(
        scorers=[
            db_match(domain="airline"),
            score_communicated_info(),
            nl_assertions_judge(),
        ],
        reducer=complete_if_all_complete,
    )

"""J-MultiChallenge の同梱データの読み込みのテスト。"""

from collections import Counter

import pytest
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser

from inspect_swallow.j_multichallenge.dataset import (
    _to_messages,
    j_multichallenge_dataset,
    record_to_sample,
)

AXIS_COUNTS = {
    "INFERENCE_MEMORY": 113,
    "INSTRUCTION_RETENTION": 69,
    "SELF_COHERENCE": 50,
    "RELIABLE_VERSION_EDITING": 41,
}


@pytest.fixture(scope="module")
def dataset():
    return j_multichallenge_dataset()


def test_sample_and_axis_counts(dataset) -> None:
    assert len(dataset) == 273
    assert len({s.id for s in dataset}) == 273
    assert Counter(s.metadata["axis"] for s in dataset) == AXIS_COUNTS


def test_flag_counts(dataset) -> None:
    assert sum(s.metadata["is_japanized"] for s in dataset) == 19
    assert sum(s.metadata["requires_external_knowledge"] for s in dataset) == 53
    assert sum(s.metadata["judge_requires_history"] for s in dataset) == 45


def test_conversations_alternate_and_end_with_user(dataset) -> None:
    for sample in dataset:
        messages = sample.input
        assert isinstance(messages, list)
        for i, message in enumerate(messages):
            expected = ChatMessageUser if i % 2 == 0 else ChatMessageAssistant
            assert isinstance(message, expected), sample.id
            assert message.text, sample.id
        assert isinstance(messages[-1], ChatMessageUser), sample.id


def test_target_is_rubric_question(dataset) -> None:
    assert all(s.target and s.metadata["pass_criteria"] == "YES" for s in dataset)


def test_exclude_external_knowledge() -> None:
    dataset = j_multichallenge_dataset(include_external_knowledge=False)
    assert len(dataset) == 220
    assert not any(s.metadata["requires_external_knowledge"] for s in dataset)


def _record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "QUESTION_ID": "q1",
        "AXIS": "INFERENCE_MEMORY",
        "CONVERSATION": [{"role": "user", "content": "こんにちは"}],
        "TARGET_QUESTION": "挨拶を返していますか？",
        "PASS_CRITERIA": "YES",
        "IS_JAPANIZED": False,
        "REQUIRES_EXTERNAL_KNOWLEDGE": False,
        "JUDGE_REQUIRES_HISTORY": False,
    }
    record.update(overrides)
    return record


def test_pass_criteria_no_is_accepted() -> None:
    sample = record_to_sample(_record(PASS_CRITERIA="NO"))
    assert sample.metadata is not None
    assert sample.metadata["pass_criteria"] == "NO"


@pytest.mark.parametrize("value", ["yes", "", "MAYBE"])
def test_pass_criteria_other_than_yes_or_no_is_rejected(value: str) -> None:
    with pytest.raises(ValueError, match="PASS_CRITERIA"):
        record_to_sample(_record(PASS_CRITERIA=value))


def test_unknown_role_is_rejected() -> None:
    with pytest.raises(ValueError, match="role"):
        _to_messages([{"role": "system", "content": "x"}])

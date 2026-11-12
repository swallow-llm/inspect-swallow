from pathlib import Path
from typing import Any

from inspect_ai.dataset import Dataset, Sample
from inspect_ai.model import ChatMessage, ChatMessageAssistant, ChatMessageUser

from inspect_swallow.utils import load_json_dataset

TASK_DIR = Path(__file__).parent
# Converted from sbintuitions/J-MultiChallenge revision 9b6b5e847f9e47c6fae1eafe5d37b6db6a86edeb.
J_MULTICHALLENGE_DATASET_PATH = str(TASK_DIR / "data" / "test.jsonl")


def j_multichallenge_dataset(include_external_knowledge: bool = True) -> Dataset:
    """Load the 273-conversation J-MultiChallenge test split.

    Args:
        include_external_knowledge: Keep the 53 samples flagged
            ``REQUIRES_EXTERNAL_KNOWLEDGE``. When False they are dropped,
            leaving 220 samples.
    """
    dataset = load_json_dataset(
        file_path=J_MULTICHALLENGE_DATASET_PATH,
        eval_name="j_multichallenge",
        sample_fields=record_to_sample,
    )
    if not include_external_knowledge:
        dataset = dataset.filter(
            lambda sample: not (sample.metadata or {})["requires_external_knowledge"]
        )
    return dataset


def record_to_sample(record: dict[str, Any]) -> Sample:
    if record["PASS_CRITERIA"] not in ("YES", "NO"):
        raise ValueError(
            f"{record['QUESTION_ID']}: PASS_CRITERIA must be 'YES' or 'NO', "
            f"got {record['PASS_CRITERIA']!r}"
        )
    return Sample(
        id=record["QUESTION_ID"],
        input=_to_messages(record["CONVERSATION"]),
        target=record["TARGET_QUESTION"],
        metadata={
            "axis": record["AXIS"],
            "pass_criteria": record["PASS_CRITERIA"],
            "is_japanized": record["IS_JAPANIZED"],
            "requires_external_knowledge": record["REQUIRES_EXTERNAL_KNOWLEDGE"],
            "judge_requires_history": record["JUDGE_REQUIRES_HISTORY"],
        },
    )


def _to_messages(conversation: list[dict[str, str]]) -> list[ChatMessage]:
    messages: list[ChatMessage] = []
    for turn in conversation:
        if turn["role"] == "user":
            messages.append(ChatMessageUser(content=turn["content"]))
        elif turn["role"] == "assistant":
            messages.append(ChatMessageAssistant(content=turn["content"]))
        else:
            raise ValueError(f"unexpected role: {turn['role']!r}")
    return messages

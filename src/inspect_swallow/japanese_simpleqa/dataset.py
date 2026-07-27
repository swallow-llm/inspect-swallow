from pathlib import Path

from inspect_ai.dataset import Dataset, FieldSpec

from inspect_swallow.utils import load_json_dataset

TASK_DIR = Path(__file__).parent
JAPANESE_SIMPLEQA_DATASET_PATH = str(TASK_DIR / "data" / "test.jsonl")


def japanese_simpleqa_dataset() -> Dataset:
    """Load the Japanese SimpleQA evaluation set.
    """
    return load_json_dataset(
        file_path=JAPANESE_SIMPLEQA_DATASET_PATH,
        eval_name="japanese_simpleqa",
        sample_fields=FieldSpec(
            input="question",
            target="answer",
            metadata=[
                "urls",
                "category",
            ],
        ),
    )

from inspect_ai.dataset import Dataset, FieldSpec

from inspect_swallow.utils import load_csv_dataset

# Google publishes the Kaggle benchmark data in this official dataset repository.
# Pin the revision so evaluation inputs do not change unexpectedly.
JAPANESE_SIMPLEQA_DATASET_REVISION = (
    "0dc97e0d28d8233463e005cdc4475cc2a13ba2dc"
)
JAPANESE_SIMPLEQA_DATASET_URL = (
    "https://huggingface.co/datasets/google/simpleqa-verified/resolve/"
    f"{JAPANESE_SIMPLEQA_DATASET_REVISION}/simpleqa_verified.csv"
)


def japanese_simpleqa_dataset() -> Dataset:
    """Load the 1,000-question Japanese SimpleQA evaluation set."""
    return load_csv_dataset(
        file_path=JAPANESE_SIMPLEQA_DATASET_URL,
        eval_name="japanese_simpleqa",
        cache_tag="japanese_simpleqa",
        sample_fields=FieldSpec(
            input="problem",
            target="answer",
            metadata=[
                "original_index",
                "topic",
                "answer_type",
                "multi_step",
                "requires_reasoning",
                "urls",
            ],
        ),
    )

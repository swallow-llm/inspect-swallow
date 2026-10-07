from inspect_ai.dataset import Dataset, FieldSpec

from inspect_swallow.utils import load_csv_dataset

# Google publishes the Kaggle benchmark data in this official dataset repository.
# Pin the revision so evaluation inputs do not change unexpectedly.
SIMPLEQA_VERIFIED_DATASET_REVISION = (
    "0dc97e0d28d8233463e005cdc4475cc2a13ba2dc"
)
SIMPLEQA_VERIFIED_DATASET_URL = (
    "https://huggingface.co/datasets/google/simpleqa-verified/resolve/"
    f"{SIMPLEQA_VERIFIED_DATASET_REVISION}/simpleqa_verified.csv"
)


def simpleqa_verified_dataset() -> Dataset:
    """Load the 1,000-question SimpleQA Verified evaluation set."""
    return load_csv_dataset(
        file_path=SIMPLEQA_VERIFIED_DATASET_URL,
        eval_name="simpleqa_verified",
        cache_tag="simpleqa_verified",
        sample_fields=FieldSpec(
            id="original_index",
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

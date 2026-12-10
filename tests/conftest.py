import pytest
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store


@pytest.fixture(autouse=True)
def _fresh_store() -> None:
    init_subtask_store(Store())

"""エラーの種類ごとに eval log に何が残るかを固定するテスト。

`score_on_error=True` の下で、打ち切りは採点され、エラーは採点されないこと。
"""

from typing import Any

import httpx
import openai
import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.log import EvalLog
from inspect_ai.model import ModelOutput, get_model
from inspect_ai.util import LimitExceededError

from inspect_swallow.tau2 import tau2_airline
from inspect_swallow.tau2.common import agents as common_agents


def _response(status: int) -> httpx.Response:
    return httpx.Response(
        status, request=httpx.Request("POST", "https://example.invalid")
    )


class _RaisingModel:
    def __init__(self, error: BaseException) -> None:
        self.error = error

    async def generate_loop(self, *args: Any, **kwargs: Any) -> ModelOutput:
        raise self.error


def _run(tmp_path: Any, error: BaseException | None, message_limit: int) -> EvalLog:
    return inspect_eval(
        tau2_airline(shuffle=False, message_limit=50),
        model="mockllm/model",
        model_roles={"user": get_model("mockllm/model")},
        limit=1,
        message_limit=message_limit,
        score_on_error=True,
        log_dir=str(tmp_path),
    )[0]


@pytest.fixture
def raising(monkeypatch: pytest.MonkeyPatch) -> Any:
    def patch(error: BaseException) -> None:
        monkeypatch.setattr(
            common_agents, "get_model", lambda *args, **kwargs: _RaisingModel(error)
        )

    return patch


def _only(log: EvalLog) -> Any:
    assert log.samples is not None
    return log.samples[0]


def test_message_limit_is_scored(tmp_path: Any) -> None:
    log = _run(tmp_path, None, message_limit=6)
    sample = _only(log)
    assert log.status == "success"
    assert sample.error is None
    assert sample.limit is not None and sample.limit.type == "message"
    assert sample.scores


def test_api_error_is_recorded_without_a_score(tmp_path: Any, raising: Any) -> None:
    raising(openai.RateLimitError("429", response=_response(429), body=None))
    log = _run(tmp_path, None, message_limit=200)
    sample = _only(log)
    assert log.status == "error"
    assert sample.error is not None
    assert "429" in sample.error.message
    assert not sample.scores


def test_other_error_is_recorded_without_a_score(tmp_path: Any, raising: Any) -> None:
    raising(RuntimeError("boom"))
    log = _run(tmp_path, None, message_limit=200)
    sample = _only(log)
    assert log.status == "error"
    assert sample.error is not None
    assert not sample.scores


def test_limit_error_from_the_model_is_scored(tmp_path: Any, raising: Any) -> None:
    raising(LimitExceededError("message", value=9, limit=8))
    log = _run(tmp_path, None, message_limit=200)
    sample = _only(log)
    assert log.status == "success"
    assert sample.error is None
    assert sample.scores

"""ツール引数の不備が ToolError としてモデルに返ることを確認するテスト。

`flights` / `passengers` / `payment_methods` は `list[Model | dict[str, Any]]` と
宣言されているため inspect_ai の引数検証を通り抜け、本体の変換で pydantic の
ValidationError が発生していた。上流 tau2 はツール呼び出しの例外をすべてモデルに
返して会話を継続する（`_vendor/tau2-bench/src/tau2/environment/environment.py`）。

便の検索が受け取る `date` も同様で、上流の翌日計算 `f"2024-05-{int(date[-2:]) + 1}"` は
'YYYY-MM-DD' 形式でない引数で ValueError を送出していた。
"""

import json

import pytest
from inspect_ai.tool import ToolError
from inspect_ai.util import Store

from inspect_swallow.tau2.airline.AirlineAgentTools import AirlineAgentTools

VALID_FLIGHT = {"flight_number": "HAT023", "date": "2024-05-20"}
VALID_PASSENGER = {"first_name": "Taro", "last_name": "Yamada", "dob": "1990-01-01"}
VALID_PAYMENT = {"payment_id": "gift_card_1", "amount": 100}


def _airline_tools(instance: str) -> AirlineAgentTools:
    tools = AirlineAgentTools(instance=instance, store=Store())
    tools.initialize()
    return tools


def _book(tools: AirlineAgentTools, **overrides: object) -> str:
    args: dict[str, object] = {
        "user_id": next(iter(tools.db.users)),
        "origin": "HND",
        "destination": "ITM",
        "flight_type": "one_way",
        "cabin": "economy",
        "flights": [VALID_FLIGHT],
        "passengers": [VALID_PASSENGER],
        "payment_methods": [VALID_PAYMENT],
        "total_baggages": 0,
        "nonfree_baggages": 0,
        "insurance": "no",
    }
    args.update(overrides)
    return tools.book_reservation(**args)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("name", "overrides", "expected"),
    [
        (
            "payment_amount_missing",
            {"payment_methods": [{"payment_id": "certificate_8045380"}]},
            "Payment",
        ),
        (
            "payment_id_misnamed",
            {"payment_methods": [{"id": "certificate_7504069", "amount": 37500}]},
            "Payment",
        ),
        (
            "flight_date_missing",
            {"flights": [{"flight_number": "HAT023"}]},
            "FlightInfo",
        ),
        (
            "passenger_dob_missing",
            {"passengers": [{"first_name": "Taro", "last_name": "Yamada"}]},
            "Passenger",
        ),
    ],
)
def test_malformed_tool_args_raise_tool_error(
    name: str, overrides: dict[str, object], expected: str
) -> None:
    tools = _airline_tools(f"test_tool_args_{name}")
    with pytest.raises(ToolError) as raised:
        _book(tools, **overrides)
    assert expected in str(raised.value)


def test_well_formed_tool_args_are_still_parsed() -> None:
    """正しい形の引数では変換が成功し、変換後の値を読むドメイン検査まで到達すること。"""
    tools = _airline_tools("test_tool_args_valid")
    with pytest.raises(ToolError) as raised:
        _book(tools)
    message = str(raised.value)
    assert "validation error" not in message
    parsed_values = (
        VALID_FLIGHT["flight_number"],
        VALID_FLIGHT["date"],
        VALID_PAYMENT["payment_id"],
    )
    assert any(str(value) in message for value in parsed_values), message


@pytest.mark.parametrize(
    "date", ["2024/05/20", "May 20, 2024", "2024-05-99", "next Monday", ""]
)
def test_malformed_date_raises_tool_error(date: str) -> None:
    """'YYYY-MM-DD' 形式でない日付が、便の検索を通る両方のツールで ToolError になること。"""
    tools = _airline_tools(f"test_date_{date}")
    for search in (tools.search_direct_flight, tools.search_onestop_flight):
        with pytest.raises(ToolError):
            search("ATL", "DFW", date)


def test_well_formed_date_still_returns_flights() -> None:
    """正しい形式の日付では検索が成功すること。"""
    tools = _airline_tools("test_date_valid")
    assert json.loads(tools.search_direct_flight("ATL", "DFW", "2024-05-19"))
    assert json.loads(tools.search_onestop_flight("ATL", "DFW", "2024-05-19"))


@pytest.mark.parametrize(
    ("date", "expected"),
    [
        ("2024-05-08", "2024-05-09"),
        ("2024-05-31", "2024-06-01"),
        ("2024-12-31", "2025-01-01"),
    ],
)
def test_next_date_is_zero_padded_and_rolls_over(date: str, expected: str) -> None:
    """翌日の日付がゼロ埋めされ、月と年をまたぐこと。"""
    tools = _airline_tools("test_next_date")
    assert tools._next_date(date) == expected

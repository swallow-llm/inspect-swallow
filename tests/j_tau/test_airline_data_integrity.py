"""J-tau Airline のデータ整合性テスト。

enum を日本語化した特殊構成のため、db.json の全値が data model の Literal 定義と
整合し、base split の全タスクがパースできることを検証する。J-tau は時刻フィールドを
`_est` から `_jst` に改名しているので、その整合も確認する。
"""

import gzip
import json

import pytest
from inspect_ai.tool import ToolError

from inspect_swallow.j_tau.airline.AirlineAgentTools import AirlineAgentTools
from inspect_swallow.j_tau.airline.data_model import FlightDB
from inspect_swallow.j_tau.airline.dataset import read_dataset
from inspect_swallow.j_tau.common.metadata import Tau2MetaData
from inspect_swallow.j_tau.common.scorer import get_expected_db
from inspect_swallow.j_tau.data_model.tasks import RewardType
from inspect_swallow.j_tau.utils import TAU2_DATA_DIR

AIRLINE_DIR = TAU2_DATA_DIR / "domains" / "airline"


def _raw_db() -> dict:
    with gzip.open(AIRLINE_DIR / "db.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def test_db_loads() -> None:
    """db.json.gz が Literal 検証を通ってロードでき、中身が非空であること。"""
    db = FlightDB.load(str(AIRLINE_DIR / "db.json.gz"))
    assert db.flights, "flights should not be empty"
    assert db.users, "users should not be empty"
    assert db.reservations, "reservations should not be empty"


def test_base_split_has_50_samples() -> None:
    """base split の 50 タスクがすべて Task.model_validate を通ること。"""
    dataset = read_dataset("AirlineAgent", shuffle=False)
    assert len(dataset) == 50


def test_enum_values_are_japanese() -> None:
    """enum 値が日本語のままであること（英語へ差し戻された場合に検出）。"""
    db = FlightDB.load(str(AIRLINE_DIR / "db.json.gz"))
    assert {r.flight_type for r in db.reservations.values()} <= {"往復", "片道"}
    assert {r.cabin for r in db.reservations.values()} <= {
        "ビジネス",
        "エコノミー",
        "ベーシックエコノミー",
    }
    assert {u.membership for u in db.users.values()} <= {
        "ゴールド会員",
        "シルバー会員",
        "一般会員",
    }


def test_flight_time_fields_are_jst() -> None:
    """時刻フィールドが `_jst` であること（J-tau の改名に追随できている）。"""
    raw = _raw_db()
    flight = next(iter(raw["flights"].values()))
    assert "scheduled_departure_time_jst" in flight
    assert not any(k.endswith("_est") for k in flight)


def test_expected_db_builds_for_every_task() -> None:
    """全タスクの gold action を再生して期待 DB を構築できること。"""
    for sample in read_dataset("AirlineAgent", shuffle=False):
        task = Tau2MetaData.model_validate(sample.metadata).task
        assert task.evaluation_criteria is not None
        get_expected_db("airline", task.evaluation_criteria.actions or [])


def test_reward_basis_is_db_and_communicate() -> None:
    """採点構成の前提。全タスクが DB+COMMUNICATE を宣言していること。"""
    for sample in read_dataset("AirlineAgent", shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        assert set(criteria.reward_basis) == {RewardType.DB, RewardType.COMMUNICATE}


def _airline_tools(instance: str) -> AirlineAgentTools:
    tools = AirlineAgentTools(instance=instance)
    tools.initialize()
    return tools


def test_list_all_airports_matches_db() -> None:
    """一覧に返す空港コードが DB のフライトに実在すること。"""
    tools = _airline_tools("test_airports")
    listed = {a["iata"] for a in json.loads(tools.list_all_airports())}
    in_db = {c for f in tools.db.flights.values() for c in (f.origin, f.destination)}
    assert listed <= in_db
    assert len(listed) == 20


def test_fees_match_policy() -> None:
    """保険料・追加手荷物料金が policy の記載額と一致すること。"""
    policy = (AIRLINE_DIR / "policy.txt").read_text(encoding="utf-8")
    assert "追加の手荷物は1個につき7,500円です。" in policy
    assert "旅行保険は搭乗者1人あたり4,500円" in policy

    tools = _airline_tools("test_fees")
    reservation_id, reservation = next(
        (rid, r)
        for rid, r in tools.db.reservations.items()
        if any(
            p.source == "クレジットカード"
            for p in tools.db.users[r.user_id].payment_methods.values()
        )
    )
    payment_id = next(
        p.id
        for p in tools.db.users[reservation.user_id].payment_methods.values()
        if p.source == "クレジットカード"
    )
    charged_before = len(reservation.payment_history)
    updated = json.loads(
        tools.update_reservation_baggages(
            reservation_id=reservation_id,
            total_baggages=reservation.total_baggages + 1,
            nonfree_baggages=reservation.nonfree_baggages + 1,
            payment_id=payment_id,
        )
    )
    charged = updated["payment_history"][charged_before:]
    assert [p["amount"] for p in charged] == [7500]


def test_insurance_fee_accepts_policy_price() -> None:
    """policy どおりの保険料を含む支払額で book_reservation が通ること。"""
    tools = _airline_tools("test_insurance")
    user_id = next(iter(tools.db.users))
    payment_id = next(iter(tools.db.users[user_id].payment_methods))
    flight_number, date, price = next(
        (number, date, status.prices["エコノミー"])
        for number, flight in tools.db.flights.items()
        for date, status in flight.dates.items()
        if getattr(status, "status", None) == "予約可能"
        and status.available_seats.get("エコノミー", 0) > 0
    )
    flight = tools.db.flights[flight_number]
    tools.book_reservation(
        user_id=user_id,
        origin=flight.origin,
        destination=flight.destination,
        flight_type="片道",
        cabin="エコノミー",
        flights=[{"flight_number": flight_number, "date": date}],
        passengers=[{"first_name": "太郎", "last_name": "山田", "dob": "1990-01-01"}],
        payment_methods=[{"payment_id": payment_id, "amount": price + 4500}],
        total_baggages=0,
        nonfree_baggages=0,
        insurance="yes",
    )


def test_tool_output_is_not_ascii_escaped() -> None:
    """ツール出力の日本語がそのまま返ること（`ensure_ascii` の回帰防止）。"""
    tools = _airline_tools("test_escaping")
    assert "\\u" not in tools.list_all_airports()
    origin, destination = next(
        (f.origin, f.destination) for f in tools.db.flights.values()
    )
    searched = [
        tools.search_direct_flight(origin=origin, destination=destination, date=date)
        for date in ("2024-05-15", "2024-05-16", "2024-05-17")
    ]
    non_empty = [s for s in searched if s != "[]"]
    assert non_empty, "expected at least one direct flight in the sampled dates"
    assert all("\\u" not in s for s in non_empty)


def test_payment_errors_are_japanese() -> None:
    """J-tau が日本語化している 2 件のエラー文が日本語であること。"""
    tools = _airline_tools("test_errors")
    user = next(
        u
        for u in tools.db.users.values()
        if any(p.source == "旅行クーポン" for p in u.payment_methods.values())
    )
    certificate_id = next(
        p.id for p in user.payment_methods.values() if p.source == "旅行クーポン"
    )
    with pytest.raises(ToolError, match="旅行クーポンは予約変更には使用できません"):
        tools._payment_for_update(user, certificate_id, 7500)

    gift_card = next(
        (p for p in user.payment_methods.values() if p.source == "ギフトカード"), None
    )
    if gift_card is None:
        user = next(
            u
            for u in tools.db.users.values()
            if any(p.source == "ギフトカード" for p in u.payment_methods.values())
        )
        gift_card = next(
            p for p in user.payment_methods.values() if p.source == "ギフトカード"
        )
    with pytest.raises(ToolError, match="ギフトカードの残高が不足しています"):
        tools._payment_for_update(user, gift_card.id, int(gift_card.amount) + 1)

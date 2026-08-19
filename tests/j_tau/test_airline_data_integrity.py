"""J-tau Airline のデータ整合性テスト。

enum を日本語化した特殊構成のため、db.json の全値が data model の Literal 定義と
整合し、base split の全タスクがパースできることを検証する。J-tau は時刻フィールドを
`_est` から `_jst` に改名しているので、その整合も確認する。
"""

import gzip
import json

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

"""J-tau Telecom のデータ整合性テスト。

enum を日本語化した特殊構成のため、DB (db.toml / user_db.toml) の全値が
data model の enum 定義と整合し、base split の全タスクがパースできることを
検証する。enum 定義とデータのどちらかが壊れた場合に検出する回帰ガード。
"""

from inspect_swallow.j_tau_telecom.telecom.data_model import (
    BillStatus,
    LineStatus,
    TelecomDB,
)
from inspect_swallow.j_tau_telecom.telecom.dataset import read_dataset
from inspect_swallow.j_tau_telecom.telecom.user_data_model import TelecomUserDB
from inspect_swallow.j_tau_telecom.utils import TAU2_DATA_DIR

TELECOM_DIR = TAU2_DATA_DIR / "domains" / "telecom"


def test_agent_db_loads() -> None:
    """db.toml が enum 検証を通ってロードでき、中身が非空であること。"""
    db = TelecomDB.load(str(TELECOM_DIR / "db.toml"))
    assert db.customers, "customers should not be empty"
    assert db.lines, "lines should not be empty"


def test_user_db_loads() -> None:
    """user_db.toml が enum 検証を通ってロードできること。"""
    TelecomUserDB.load(str(TELECOM_DIR / "user_db.toml"))


def test_base_split_has_114_samples() -> None:
    """base split の 114 タスクがすべて Task.model_validate を通ること。"""
    dataset = read_dataset("TelecomAgent", shuffle=False)
    assert len(dataset) == 114


def test_enum_values_are_japanese() -> None:
    """enum 値が日本語のままであること（英語へ差し戻された場合に検出）。"""
    assert LineStatus.ACTIVE.value == "有効"
    assert BillStatus.PAID.value == "支払い済み"

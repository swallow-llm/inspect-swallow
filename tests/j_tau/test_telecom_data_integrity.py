"""J-tau Telecom のデータ整合性テスト。

enum を日本語化した特殊構成のため、DB (db.toml / user_db.toml) の全値が
data model の enum 定義と整合し、base split の全タスクがパースできることを
検証する。enum 定義とデータのどちらかが壊れた場合に検出する回帰ガード。
"""

from pathlib import Path

from inspect_swallow.j_tau.telecom.data_model import (
    BillStatus,
    LineStatus,
    TelecomDB,
)
from inspect_swallow.j_tau.telecom.TelecomAgentTools import TelecomAgentTools
from inspect_swallow.j_tau.telecom.TelecomUserTools import TelecomUserTools
from inspect_swallow.j_tau.telecom.dataset import read_dataset
from inspect_swallow.j_tau.telecom.utils import safe_json_dumps
from inspect_swallow.j_tau.telecom.user_data_model import TelecomUserDB
from inspect_swallow.j_tau.utils import TAU2_DATA_DIR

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


def test_db_amounts_are_jpy() -> None:
    """金額が JPY 表記であること（J-tau v0.2.0 の再同期が戻された場合に検出）。"""
    db = TelecomDB.load(str(TELECOM_DIR / "db.toml"))
    plan = next(p for p in db.plans if p.plan_id == "P1001")
    assert plan.price_per_month == 6000.0
    assert plan.data_refueling_price_per_gb == 750.0


def test_no_usd_notation_in_agent_visible_strings() -> None:
    """エージェントに渡る文字列に USD 表記が残っていないこと。"""
    telecom_pkg = Path(__file__).parents[2] / "src" / "inspect_swallow" / "j_tau" / "telecom"
    offenders = [
        f.name
        for f in sorted(telecom_pkg.glob("*.py"))
        if "USD" in f.read_text(encoding="utf-8")
        or "$" in f.read_text(encoding="utf-8")
    ]
    assert not offenders, f"USD/$ notation remains in {offenders}"


def test_app_lookup_accepts_display_name() -> None:
    """端末アプリを辞書キーと日本語の `app_name` の両方で解決できること。

    user_db.toml のキーは英語（`messaging` / `browser`）だが `app_name` は日本語
    なので、J-tau は両方を受ける `_resolve_app` を持つ。キー直参照に戻ると
    日本語で問い合わせたユーザーシミュレータが「未インストール」を受け取る。
    """
    tools = TelecomUserTools(instance="test_app_lookup")
    tools.initialize()

    assert tools._check_installed_apps() == ["メッセージ", "ブラウザ"]
    for key, display_name in (("messaging", "メッセージ"), ("browser", "ブラウザ")):
        for queried in (key, display_name):
            assert tools._resolve_app(queried) is not None
            assert display_name in tools.check_app_permissions(queried)
            assert display_name in tools.check_app_status(queried)
    assert tools._resolve_app("存在しないアプリ") is None

    granted, message = tools._grant_app_permission("メッセージ", "storage")
    assert granted
    assert "メッセージ" in message


def test_tool_output_is_not_ascii_escaped() -> None:
    """ツール出力の日本語がそのまま返ること（`ensure_ascii` の回帰防止）。"""
    assert "\\u" not in safe_json_dumps({"status": "有効", "plan": "プランA"})

    tools = TelecomAgentTools(instance="test_escaping")
    tools.initialize()
    customer = tools.db.customers[0]
    assert "\\u" not in safe_json_dumps(tools.get_customer_by_id(customer.customer_id))
    assert "\\u" not in safe_json_dumps(
        tools.get_details_by_id(tools.db.lines[0].line_id)
    )
    assert "\\u" not in safe_json_dumps(tools.get_bills_for_customer(customer.customer_id))

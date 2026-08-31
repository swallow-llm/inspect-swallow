"""J-tau Retail のデータ整合性テスト。

enum を日本語化した特殊構成のため、db.json の全値が data model の Literal 定義と
整合し、base split の全タスクがパースできることを検証する。retail は採点に
nl_assertions の judge を使うので、その前提となる reward_basis も確認する。
"""

import asyncio

from inspect_swallow.j_tau.common.metadata import Tau2MetaData
from inspect_swallow.j_tau.common.scorer import get_expected_db
from inspect_swallow.j_tau.data_model.tasks import RewardType
from inspect_swallow.j_tau.retail.RetailAgentTools import RetailAgentTools
from inspect_swallow.j_tau.retail.data_model import RetailDB
from inspect_swallow.j_tau.retail.dataset import read_dataset
from inspect_swallow.j_tau.retail.tools import (
    all_retail_tools,
    list_all_product_types,
)
from inspect_swallow.j_tau.utils import TAU2_DATA_DIR

RETAIL_DIR = TAU2_DATA_DIR / "domains" / "retail"


def test_db_loads() -> None:
    """db.json.gz が Literal 検証を通ってロードでき、中身が非空であること。"""
    db = RetailDB.load(str(RETAIL_DIR / "db.json.gz"))
    assert db.products, "products should not be empty"
    assert db.users, "users should not be empty"
    assert db.orders, "orders should not be empty"


def test_base_split_has_114_samples() -> None:
    """base split の 114 タスクがすべて Task.model_validate を通ること。"""
    dataset = read_dataset("RetailAgent", shuffle=False)
    assert len(dataset) == 114


def test_enum_values_are_japanese() -> None:
    """enum 値が日本語のままであること（英語へ差し戻された場合に検出）。"""
    db = RetailDB.load(str(RETAIL_DIR / "db.json.gz"))
    assert {o.status for o in db.orders.values()} <= {
        "処理済み",
        "保留中",
        "保留中（アイテム変更済み）",
        "配達済み",
        "キャンセル済み",
        "交換リクエスト済み",
        "返品リクエスト済み",
    }
    sources = {m.source for u in db.users.values() for m in u.payment_methods.values()}
    assert sources <= {"クレジットカード", "PayPal", "ギフトカード"}


def test_address2_is_optional() -> None:
    """address2 が任意項目で空文字列を受け付けること。

    J-tau は address2 を Optional にしている。実データには null は無く、タスクの
    action 引数に空文字列が入るため、その両方を受けられることを確認する。
    """
    from inspect_swallow.j_tau.retail.data_model import UserAddress

    assert UserAddress(
        address1="a", city="c", country="JP", state="s", zip="000-0000"
    ).address2 is None
    assert (
        UserAddress(
            address1="a", address2="", city="c", country="JP", state="s", zip="000-0000"
        ).address2
        == ""
    )


def test_expected_db_builds_for_every_task() -> None:
    """全タスクの gold action を再生して期待 DB を構築できること。

    get_item_details のようなツールが欠けていると AttributeError で落ちる。
    """
    for sample in read_dataset("RetailAgent", shuffle=False):
        task = Tau2MetaData.model_validate(sample.metadata).task
        assert task.evaluation_criteria is not None
        get_expected_db("retail", task.evaluation_criteria.actions or [])


def test_reward_basis_uses_nl_assertions() -> None:
    """採点構成の前提。112 タスクが DB+NL_ASSERTION、2 タスクが DB のみ。"""
    counts: dict[frozenset[RewardType], int] = {}
    for sample in read_dataset("RetailAgent", shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        key = frozenset(criteria.reward_basis)
        counts[key] = counts.get(key, 0) + 1
    assert counts[frozenset({RewardType.DB, RewardType.NL_ASSERTION})] == 112
    assert counts[frozenset({RewardType.DB})] == 2


def test_judge_is_called_for_40_tasks() -> None:
    """judge を呼ぶのは nl_assertions が非空の 40 タスクだけであること。"""
    judged = 0
    for sample in read_dataset("RetailAgent", shuffle=False):
        criteria = Tau2MetaData.model_validate(sample.metadata).task.evaluation_criteria
        assert criteria is not None
        if RewardType.NL_ASSERTION in criteria.reward_basis and criteria.nl_assertions:
            judged += 1
    assert judged == 40


def test_get_item_details_is_registered() -> None:
    """sierra 本家にあり inspect_evals では欠けていたツールが登録されていること。"""
    assert "get_item_details" in {t.__name__ for t in all_retail_tools}


def test_tool_output_is_not_ascii_escaped() -> None:
    """ツール出力の日本語がそのまま返ること（`ensure_ascii` の回帰防止）。"""
    tools = RetailAgentTools(instance="test_escaping")
    tools.initialize()

    product_types = asyncio.run(list_all_product_types()())
    assert "\\u" not in product_types
    assert "バックパック" in product_types

    product_id = next(iter(tools.db.products))
    variant_id = next(iter(tools.db.products[product_id].variants))
    for output in (
        tools.get_user_details(next(iter(tools.db.users))),
        tools.get_order_details(next(iter(tools.db.orders))),
        tools.get_product_details(product_id),
        tools.get_item_details(variant_id),
    ):
        assert "\\u" not in output


def test_addresses_are_localized() -> None:
    """住所の固有名詞が日本にローカライズされていること。"""
    db = RetailDB.load(str(RETAIL_DIR / "db.json.gz"))
    addresses = [u.address for u in db.users.values() if u.address is not None]
    assert addresses
    assert {a.country for a in addresses} == {"日本"}
    assert all(a.state.endswith(("都", "道", "府", "県")) for a in addresses)

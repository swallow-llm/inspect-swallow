"""Toolkit for the telecom system."""

from datetime import date

from inspect_ai.tool import Tool, tool

from inspect_swallow.j_tau_telecom.common.tools import transfer_to_human_agents
from inspect_swallow.j_tau_telecom.telecom.environment import get_environment
from inspect_swallow.j_tau_telecom.telecom.TelecomAgentTools import TelecomAgentTools
from inspect_swallow.j_tau_telecom.telecom.utils import safe_json_dumps


def get_telecom_agent_tools() -> TelecomAgentTools:
    return get_environment().tools


@tool
def get_customer_by_phone() -> Tool:
    async def execute(phone_number: str) -> str:
        """
        主連絡先または電話番号で顧客を検索します。

        Args:
            phone_number: 検索する電話番号。

        Returns:
            Customer object if found, None otherwise.
        """
        tools = get_telecom_agent_tools()
        return tools.get_customer_by_phone(phone_number).model_dump_json()

    return execute


@tool
def get_customer_by_id() -> Tool:
    async def execute(customer_id: str) -> str:
        """
        顧客IDで顧客情報を取得します。

        Args:
            customer_id: 顧客の一意の識別子。

        Returns:
            Customer object if found, None otherwise.
        """
        tools = get_telecom_agent_tools()
        return tools.get_customer_by_id(customer_id).model_dump_json()

    return execute


@tool
def get_customer_by_name() -> Tool:
    async def execute(full_name: str, dob: str) -> str:
        """
        氏名と生年月日で顧客を検索します。同姓同名などの場合は複数該当することがありますが、生年月日を指定することで（同一人物かどうかの）識別が可能です。

        Args:
            full_name: 顧客のフルネーム。
            dob: 本人確認用の生年月日（YYYY-MM-DD形式）。

        Returns:
            List of matching Customer objects.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        return safe_json_dumps(
            [c.model_dump() for c in tools.get_customer_by_name(full_name, dob)]
        )

    return execute


@tool
def get_details_by_id() -> Tool:
    async def execute(id: str) -> str:
        """
        指定されたIDの詳細情報を取得します。

        IDは、顧客（Customer）、回線（Line）、端末（Device）、請求（Bill）、またはプラン（Plan）のいずれかの有効なIDである必要があります。

        Args:
            id: 取得対象のオブジェクトのID。

        Returns:
            The object corresponding to the ID.

        Raises:
            ToolError: If the ID is not found or if the ID format is invalid.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        out_dict = tools.get_details_by_id(id)
        for k, v in out_dict.items():
            if isinstance(v, date):
                out_dict[k] = v.isoformat()
        return safe_json_dumps(out_dict)

    return execute


@tool
def suspend_line() -> Tool:
    async def execute(customer_id: str, line_id: str, reason: str) -> str:
        """
        指定した回線を利用停止にします（最大6か月）。

        前提条件：回線のステータスが「有効」であること。
        処理内容：回線ステータスを「利用停止」に設定し、利用停止開始日を記録します。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: 利用停止にする回線のID。
            reason: 利用停止の理由。

        Returns:
            Dictionary with success status, message, and updated line if applicable.

        Raises:
            ToolError: If customer or line not found, or if line is not active.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        return safe_json_dumps(tools.suspend_line(customer_id, line_id, reason))

    return execute


@tool
def resume_line() -> Tool:
    async def execute(customer_id: str, line_id: str) -> str:
        """
        利用停止中の回線を再開します。

        前提条件：回線のステータスが「利用停止」または「有効化待ち」であること。
        処理内容：回線ステータスを「有効」に設定し、利用停止開始日をクリアします。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: 再開する回線のID。

        Returns:
            Dictionary with success status, message, and updated line if applicable.

        Raises:
            ToolError: If customer or line not found, or if line is not suspended or pending activation.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        return safe_json_dumps(tools.resume_line(customer_id, line_id))

    return execute


@tool
def get_bills_for_customer() -> Tool:
    async def execute(customer_id: str, limit: int = 12) -> str:
        """
        顧客の請求書一覧を新しい順に取得します。

        Args:
            customer_id: 顧客のID。
            limit: 取得する請求書の最大件数。

        Returns:
            List of Bill objects, ordered by issue date (newest first).

        Raises:
            ToolError: If the customer is not found.
        """
        tools = get_telecom_agent_tools()
        return safe_json_dumps(
            [b.model_dump() for b in tools.get_bills_for_customer(customer_id, limit)]
        )

    return execute


@tool
def send_payment_request() -> Tool:
    async def execute(customer_id: str, bill_id: str) -> str:
        """
        指定した請求書の支払いリクエストを顧客に送信します。

        前提条件：
            - 顧客が存在すること
            - 請求書が存在し、対象顧客のものであること
            - 同顧客で既に「支払い待ち」の請求書がないこと
        処理内容：請求書のステータスを「支払い待ち」に設定し、顧客に通知します。
        注意：このメソッドは請求書が既に支払い済みかどうかを確認しません。
        必ず請求書のステータスを確認してから呼び出してください。

        Args:
            customer_id: 請求書を所有する顧客のID。
            bill_id: 支払いリクエストを送信する請求書のID。

        Returns:
            Message indicating the payment request has been sent.

        Raises:
            ToolError: If customer not found, bill not found, or if another bill is already awaiting payment.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        return tools.send_payment_request(customer_id, bill_id)

    return execute


@tool
def get_data_usage() -> Tool:
    # Turn off ruff for the docstring because we want to preserve its formatting exactly as it is in the tau2 benchmark.

    async def execute(customer_id: str, line_id: str) -> str:
        """
        当月請求サイクルにおける回線のデータ使用量（データチャージ量、データ上限値、および請求サイクル終了日を含む）を取得します。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: 使用量を確認する回線のID。

        Returns:
            Dictionary with usage information.

        Raises:
            ToolError: If customer, line, or plan not found.
        """  # noqa: D205 preserve formatting from tau2
        tools = get_telecom_agent_tools()
        return safe_json_dumps(tools.get_data_usage(customer_id, line_id))

    return execute


@tool
def enable_roaming() -> Tool:
    async def execute(customer_id: str, line_id: str) -> str:
        """
        回線の国際ローミングを有効にします。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: ローミングを有効にする回線のID。

        Returns:
            Message indicating the roaming has been enabled.

        Raises:
            ToolError: If customer or line not found.
        """
        tools = get_telecom_agent_tools()
        return tools.enable_roaming(customer_id, line_id)

    return execute


@tool
def disable_roaming() -> Tool:
    async def execute(customer_id: str, line_id: str) -> str:
        """
        回線の国際ローミングを無効にします。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: ローミングを無効にする回線のID。

        Returns:
            Message indicating the roaming has been enabled.

        Raises:
            ToolError: If customer or line not found.
        """
        tools = get_telecom_agent_tools()
        return tools.disable_roaming(customer_id, line_id)

    return execute


@tool
def refuel_data() -> Tool:
    async def execute(customer_id: str, line_id: str, gb_amount: float) -> str:
        """指定した回線にデータを追加チャージし、顧客の請求に加算します。

        前提条件：回線のステータスが「有効」で、顧客が回線を所有していること。
        処理内容：回線にデータを追加し、プランのチャージ単価に基づいて請求します。

        Args:
            customer_id: 回線を所有する顧客のID。
            line_id: データを追加する回線のID。
            gb_amount: 追加するデータ量（GB単位）。

        Returns:
            Dictionary with success status, message, charge amount, and updated line if applicable.

        Raises:
            ToolError: If customer, line, or plan not found, or if checks fail.
        """
        tools = get_telecom_agent_tools()
        return safe_json_dumps(tools.refuel_data(customer_id, line_id, gb_amount))

    return execute


all_telecom_agent_tools = [
    get_customer_by_phone,
    get_customer_by_id,
    get_customer_by_name,
    get_details_by_id,
    suspend_line,
    resume_line,
    get_bills_for_customer,
    send_payment_request,
    get_data_usage,
    enable_roaming,
    disable_roaming,
    transfer_to_human_agents,
    refuel_data,
]

"""Toolkit for the retail domain. Closely adapted from https://github.com/sierra-research/tau2-bench/blob/377cecff73b873e63430a0acfce00e0eff024855/src/tau2/domains/retail/tools.py"""

import json

from inspect_ai.tool import Tool, ToolError, tool
from inspect_ai.util import store_as

from inspect_swallow.j_tau.retail.RetailAgentTools import RetailAgentTools


def get_retail_tools() -> RetailAgentTools:
    retail_tools = store_as(RetailAgentTools, "RetailTools")
    retail_tools.initialize()
    return retail_tools


@tool
def cancel_pending_order() -> Tool:
    async def execute(order_id: str, reason: str) -> str:
        """
        保留中の注文をキャンセルします。注文がすでに処理済み、
        または配送済みの場合はキャンセルできません。エージェントはキャンセルの詳細を説明し、
        処理を進めるためにユーザーに明示的な確認を求める必要があります。
        ユーザーが同意した場合、注文ステータスは「キャンセル済み」に変更され、代金が払い戻されます。
        決済にギフトカードが使用されていた場合、払い戻しは即座にユーザーのギフトカード残高に追加されます。
        それ以外の場合、払い戻しの処理には5〜7営業日かかります。この関数は、キャンセル後の注文詳細を返します。

        Args:
            order_id: 注文ID（例: '#W0000000'）。注文IDの先頭に「#」記号があることに注意してください。
            reason: キャンセルの理由。'不要になった'または '間違えて注文した'のいずれかである必要があります。

        Returns:
            Order: The order details after the cancellation.
        """  # noqa: D205 preserve formatting from tau2
        retail_tools = get_retail_tools()
        return retail_tools.cancel_pending_order(order_id, reason)

    return execute


@tool
def exchange_delivered_order_items() -> Tool:
    async def execute(
        order_id: str,
        item_ids: list[str],
        new_item_ids: list[str],
        payment_method_id: str,
    ) -> str:
        """配達済みの注文の商品を、同じ製品タイプの新しい商品に交換します。
        配達済みの注文に対しては、エージェントによる返品または交換は1回のみ行うことができます。
        エージェントは交換の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。
            item_ids: 交換対象の商品ID。それぞれ '1008292230' のような形式です。リスト内に重複する商品が含まれる可能性があります。
            new_item_ids: 交換先となる新しい商品ID。それぞれ '1008292230' のような形式です。
                         リスト内に重複する商品が含まれる可能性があります。各新しい商品IDは、
                         同じ位置にある商品IDと一致し、かつ同じ製品のものである必要があります。
            payment_method_id: 商品の価格差額を支払う、または返金を受け取るための決済手段ID。
                             'gift_card_0000000' や 'credit_card_0000000' など。これらはユーザーまたは
                             注文の詳細から確認できます。

        Returns:
            Order: The order details after the exchange.

        Raises:
            ToolError: If the order is not delivered.
            ToolError: If the items to be exchanged do not exist.
            ToolError: If the new items do not exist or do not match the old items.
            ToolError: If the number of items to be exchanged does not match.
        """  # noqa: D205 preserve formatting from tau2
        retail_tools = get_retail_tools()
        return retail_tools.exchange_delivered_order_items(
            order_id, item_ids, new_item_ids, payment_method_id
        )

    return execute


@tool
def find_user_id_by_name_zip() -> Tool:
    async def execute(first_name: str, last_name: str, zip: str) -> str:
        """名、姓、郵便番号からユーザーIDを検索します。
        ユーザーが見つからない場合、この関数はエラーメッセージを返します。デフォルトでは、メールアドレスで
        ユーザーIDを検索するため、メールアドレスでユーザーが見つからない場合、またはユーザーが
        メールアドレスを覚えていない場合にのみ、この関数を呼び出してください。

        Args:
            first_name: 顧客のファーストネーム（名）。'太郎' など。
            last_name: 顧客のラストネーム（姓）。'田中' など。
            zip: 顧客の郵便番号。'123-4567' など。

        Returns:
            str: The user id if found, otherwise an error message.

        Raises:
            ToolError: If the user is not found.
        """  # noqa: D205 preserve formatting from tau2
        retail_tools = get_retail_tools()
        return retail_tools.find_user_id_by_name_zip(first_name, last_name, zip)

    return execute


@tool
def find_user_id_by_email() -> Tool:
    async def execute(email: str) -> str:
        """メールアドレスからユーザーIDを検索します。ユーザーが見つからない場合、この関数はエラーメッセージを返します。

        Args:
            email: ユーザーのメールアドレス。'something@example.com' など。

        Returns:
            str: The user id if found, otherwise an error message.

        Raises:
            ToolError: If the user is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.find_user_id_by_email(email)

    return execute


@tool
def get_order_details() -> Tool:
    async def execute(order_id: str) -> str:
        """注文のステータスと詳細を取得します。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。

        Returns:
            Order: The order details.

        Raises:
            ToolError: If the order is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.get_order_details(order_id)

    return execute


@tool
def get_item_details() -> Tool:
    async def execute(item_id: str) -> str:
        """商品の在庫詳細を取得します。

        Args:
            item_id: '6086499569' のような商品ID。商品IDは製品ID（product id）とは異なることに注意してください。

        Returns:
            Variant: The item details.

        Raises:
            ToolError: If the item is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.get_item_details(item_id)

    return execute


@tool
def get_product_details() -> Tool:
    async def execute(product_id: str) -> str:
        """製品の在庫詳細を取得します。

        Args:
            product_id: '6086499569' のような製品ID。製品IDは商品ID（item id）とは異なることに注意してください。

        Returns:
            Product: The product details.

        Raises:
            ToolError: If the product is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.get_product_details(product_id)

    return execute


@tool
def get_user_details() -> Tool:
    async def execute(user_id: str) -> str:
        """ユーザーの詳細（注文履歴を含む）を取得します。

        Args:
            user_id: 'sara_doe_496' のようなユーザーID。

        Returns:
            User: The user details.

        Raises:
            ToolError: If the user is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.get_user_details(user_id)

    return execute


@tool
def list_all_product_types() -> Tool:
    async def execute() -> str:
        """すべての製品タイプの名称と製品IDを一覧表示します。
        各製品には、ユニークな商品IDとオプションを持つ、さまざまな異なる商品があります。
        ストア内には50種類の製品のみが存在します。

        Returns:
            str: A JSON string mapping product names to their product IDs, sorted alphabetically by name.
        """  # noqa: D205 preserve formatting from tau2
        retail_tools = get_retail_tools()
        product_dict = retail_tools.list_all_product_types()
        return json.dumps(product_dict, sort_keys=True, ensure_ascii=False)

    return execute


@tool
def modify_pending_order_address() -> Tool:
    async def execute(
        order_id: str,
        address1: str,
        address2: str,
        city: str,
        state: str,
        country: str,
        zip: str,
    ) -> str:
        """保留中（未発送）の注文の配送先住所を変更します。
        エージェントは変更の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。
            address1: 住所の1行目。'1-2-3' など。
            address2: 住所の2行目。'丸の内マンション 100' や空文字 '' など。
            city: 市区町村。'千代田区丸の内' など。
            state: 州・都道府県。'東京都' など。
            country: 国。'日本' など。
            zip: 郵便番号。'123-4567' など。

        Returns:
            Order: The order details after the modification.

        Raises:
            ToolError: If the order is not pending.
        """
        retail_tools = get_retail_tools()
        return retail_tools.modify_pending_order_address(
            order_id, address1, address2, city, state, country, zip
        )

    return execute


@tool
def modify_pending_order_items() -> Tool:
    async def execute(
        order_id: str,
        item_ids: list[str],
        new_item_ids: list[str],
        payment_method_id: str,
    ) -> str:
        """保留中（未発送）の注文の商品を、同じ製品でオプションが異なる新しい商品に変更します。
        保留中の注文に対して、この関数は1回のみ呼び出すことができます。
        エージェントは変更の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。
            item_ids: 変更対象の商品ID。それぞれ '1008292230' のような形式です。リスト内に重複する商品が含まれる可能性があります。
            new_item_ids: 変更先となる新しい商品ID。それぞれ '1008292230' のような形式です。
                         リスト内に重複する商品が含まれる可能性があります。各新しい商品IDは、
                         同じ位置にある商品IDと一致し、かつ同じ製品のものである必要があります。
            payment_method_id: 商品の価格差額を支払う、または返金を受け取るための決済手段ID。
                             'gift_card_0000000' や 'credit_card_0000000' など。これらはユーザーまたは
                             注文の詳細から確認できます。

        Returns:
            Order: The order details after the modification.

        Raises:
            ToolError: If the order is not pending.
            ToolError: If the items to be modified do not exist.
            ToolError: If the new items do not exist or do not match the old items.
            ToolError: If the number of items to be modified does not match.
        """
        retail_tools = get_retail_tools()
        return retail_tools.modify_pending_order_items(
            order_id, item_ids, new_item_ids, payment_method_id
        )

    return execute


@tool
def modify_pending_order_payment() -> Tool:
    async def execute(
        order_id: str,
        payment_method_id: str,
    ) -> str:
        """保留中（未発送）の注文の決済手段を変更します。
        エージェントは変更の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。
            payment_method_id: 商品の価格差額を支払う、または返金を受け取るための決済手段ID。
                             'gift_card_0000000' や 'credit_card_0000000' など。これらはユーザーまたは
                             注文の詳細から確認できます。

        Returns:
            Order: The order details after the modification.

        Raises:
            ToolError: If the order is not pending.
            ToolError: If the payment method does not exist.
            ToolError: If the payment history has more than one payment.
            ToolError: If the new payment method is the same as the current one.
        """
        retail_tools = get_retail_tools()
        return retail_tools.modify_pending_order_payment(order_id, payment_method_id)

    return execute


@tool
def modify_user_address() -> Tool:
    async def execute(
        user_id: str,
        address1: str,
        address2: str,
        city: str,
        state: str,
        country: str,
        zip: str,
    ) -> str:
        """ユーザーのデフォルトの配送先住所を変更します。
        エージェントは変更の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。

        Args:
            user_id: 'sara_doe_496' のようなユーザーID。。
            address1: 住所の1行目。'1-2-3' など。
            address2: 住所の2行目。'丸の内マンション 100' や空文字 '' など。
            city: 市区町村。'千代田区丸の内' など。
            state: 州・都道府県。'東京都' など。
            country: 国。'日本' など。
            zip: 郵便番号。'123-4567' など。

        Returns:
            User: The user details after the modification.

        Raises:
            ToolError: If the user is not found.
        """
        retail_tools = get_retail_tools()
        return retail_tools.modify_user_address(
            user_id, address1, address2, city, state, country, zip
        )

    return execute


@tool
def return_delivered_order_items() -> Tool:
    async def execute(
        order_id: str,
        item_ids: list[str],
        payment_method_id: str,
    ) -> str:
        """配達済みの注文の一部商品を返品します。
        注文ステータスは「返品リクエスト済み」に変更されます。
        エージェントは返品の詳細を説明し、処理を進めるためにユーザーから明示的な同意を得る必要があります。
        商品の返品方法および返送先に関するフォローアップメールがユーザーに届きます。

        Args:
            order_id: '#W0000000' のような注文ID。注文IDの先頭に「#」記号があることに注意してください。
            item_ids: 返品対象の商品ID。それぞれ '1008292230' のような形式です。リスト内に重複する商品が含まれる可能性があります。
            payment_method_id: 商品の価格差額を支払う、または返金を受け取るための決済手段ID。
                             'gift_card_0000000' や 'credit_card_0000000' など。これらはユーザーまたは
                             注文の詳細から確認できます。

        Returns:
            Order: The order details after requesting the return.

        Raises:
            ToolError: If the order is not delivered.
            ToolError: If the payment method is not the original payment method or a gift card.
            ToolError: If the items to be returned do not exist.
        """  # noqa: D205 preserve formatting from tau2
        retail_tools = get_retail_tools()
        return retail_tools.return_delivered_order_items(
            order_id, item_ids, payment_method_id
        )

    return execute


@tool
def calculate() -> Tool:
    async def execute(expression: str) -> str:
        """
        数式の計算結果を算出します。

        Args:
            expression: 計算する数式（例: '2 + 2'）。数式には、数値、演算子（+, -, *, /）、括弧、スペースを含めることができます。

        Returns:
            The result of the mathematical expression.

        Raises:
            ToolError: If the expression is invalid.
        """
        if not all(char in "0123456789+-*/(). " for char in expression):
            raise ToolError("Invalid characters in expression")
        return str(round(float(eval(expression, {"__builtins__": None}, {})), 2))

    return execute


@tool
def transfer_to_human_agents() -> Tool:
    async def execute(summary: str) -> str:
        """
        ユーザーの問題の要約を添えて、ユーザーを人間のエージェントに転送します。

        以下の場合にのみ転送してください。
         - ユーザーが明示的に人間のエージェントを求めている場合
         - ポリシーおよび利用可能なツールでは、ユーザーの問題を解決できない場合

        Args:
            summary: ユーザーの問題の要約。

        Returns:
            A message indicating the user has been transferred to a human agent.
        """  # noqa: D205 preserve formatting from tau2
        return "Transfer successful"

    return execute


all_retail_tools = [
    calculate,
    cancel_pending_order,
    exchange_delivered_order_items,
    find_user_id_by_name_zip,
    find_user_id_by_email,
    get_order_details,
    get_item_details,
    get_product_details,
    get_user_details,
    list_all_product_types,
    modify_pending_order_address,
    modify_pending_order_items,
    modify_pending_order_payment,
    modify_user_address,
    return_delivered_order_items,
    transfer_to_human_agents,
]

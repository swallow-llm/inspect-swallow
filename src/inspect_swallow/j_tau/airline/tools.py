"""Tool wrappers for the airline reservation system."""

from typing import Any

from inspect_ai.tool import Tool, ToolError, tool

from inspect_swallow.j_tau.airline.AirlineAgentTools import get_airline_tools
from inspect_swallow.j_tau.airline.data_model import (
    CabinClass,
    FlightInfo,
    FlightType,
    Insurance,
    Passenger,
    Payment,
)


@tool
def book_reservation() -> Tool:
    async def execute(
        user_id: str,
        origin: str,
        destination: str,
        flight_type: FlightType,
        cabin: CabinClass,
        flights: list[FlightInfo | dict[str, Any]],
        passengers: list[Passenger | dict[str, Any]],
        payment_methods: list[Payment | dict[str, Any]],
        total_baggages: int,
        nonfree_baggages: int,
        insurance: Insurance,
    ) -> str:
        """
        予約を行います。

        Args:
            user_id: 予約を行うユーザーのID（例: 'sara_doe_496'）。
            origin: 出発都市のIATAコード（例: 'ITM'）。
            destination: 到着都市のIATAコード（例: 'HND'）。
            flight_type: フライトの種類（例: '片道'、'往復'）。
            cabin: 座席クラス（例: 'ベーシックエコノミー'、'エコノミー'、'ビジネス'）。
            flights: 各フライト（区間）の詳細情報を含むオブジェクトの配列。
            passengers: 各乗客の詳細情報を含むオブジェクトの配列。
            payment_methods: 各支払い方法の詳細情報を含むオブジェクトの配列。
            total_baggages: 予約する手荷物の総数。
            nonfree_baggages: 予約する有料手荷物の数。
            insurance: 保険適用の有無。

        Returns:
            The created reservation as JSON.

        Raises:
            ToolError: If the user is not found.
            ToolError: If the flight is not available.
            ToolError: If there are not enough seats.
            ToolError: If the payment method is not found.
            ToolError: If there is not enough balance in the payment method.
            ToolError: If the payment amount does not match the total price.
        """
        airline_tools = get_airline_tools()
        return airline_tools.book_reservation(
            user_id=user_id,
            origin=origin,
            destination=destination,
            flight_type=flight_type,
            cabin=cabin,
            flights=flights,
            passengers=passengers,
            payment_methods=payment_methods,
            total_baggages=total_baggages,
            nonfree_baggages=nonfree_baggages,
            insurance=insurance,
        )

    return execute


@tool
def cancel_reservation() -> Tool:
    async def execute(reservation_id: str) -> str:
        """
        すべての予約をキャンセルします。

        Args:
            reservation_id: 予約ID（例: '8JX2WO'）。

        Returns:
            The updated reservation.

        Raises:
            ToolError: If the reservation is not found.
        """
        airline_tools = get_airline_tools()
        return airline_tools.cancel_reservation(reservation_id)

    return execute


@tool
def get_reservation_details() -> Tool:
    async def execute(reservation_id: str) -> str:
        """
        予約の詳細情報を取得します。

        Args:
            reservation_id: 予約ID（例: '8JX2WO'）。

        Returns:
            The reservation details.

        Raises:
            ToolError: If the reservation is not found.
        """
        airline_tools = get_airline_tools()
        return airline_tools.get_reservation_details(reservation_id)

    return execute


@tool
def get_user_details() -> Tool:
    async def execute(user_id: str) -> str:
        """
        ユーザーの予約情報を含む詳細情報を取得すします。

        Args:
            user_id: ユーザーID（例: 'sara_doe_496'）。

        Returns:
            The user details.

        Raises:
            ToolError: If the user is not found.
        """
        airline_tools = get_airline_tools()
        return airline_tools.get_user_details(user_id)

    return execute


@tool
def list_all_airports() -> Tool:
    async def execute() -> str:
        """利用可能なすべての空港のリストを取得します。

        Returns:
            A JSON array of airport objects with IATA codes and city names.
        """
        airline_tools = get_airline_tools()
        return airline_tools.list_all_airports()

    return execute


@tool
def search_direct_flight() -> Tool:
    async def execute(origin: str, destination: str, date: str) -> str:
        """
        特定の日にちにおける2つの都市間の直行便を検索する。

        Args:
            origin: 3文字の出発地空港コード（例: 'HND'）。
            destination: 3文字の目的地空港コード（例: 'KIX'）。
            date: 'YYYY-MM-DD' 形式のフライト日程（例: '2024-01-01'）。

        Returns:
            The direct flights between the two cities on the specific date.
        """
        airline_tools = get_airline_tools()
        return airline_tools.search_direct_flight(origin, destination, date)

    return execute


@tool
def search_onestop_flight() -> Tool:
    async def execute(origin: str, destination: str, date: str) -> str:
        """
        特定の日にちにおける2つの都市間の経由便（1回乗り継ぎ）を検索します。

        Args:
                origin: 3文字の出発地空港コード（例: 'HND'）。
                destination: 3文字の目的地空港コード（例: 'KIX'）。
                date: 'YYYY-MM-DD' 形式のフライト日程（例: '2024-05-01'）。

        Returns:
            A list of pairs of DirectFlight objects.
        """
        airline_tools = get_airline_tools()
        return airline_tools.search_onestop_flight(origin, destination, date)

    return execute


@tool
def send_certificate() -> Tool:
    async def execute(user_id: str, amount: int) -> str:
        """
        ユーザーに旅行クーポンを送付します。慎重に実行すること！

        Args:
                user_id: 予約を行うユーザーのID（例: 'sara_doe_496'）。
                amount: 送付する旅行クーポンの金額。

        Returns:
            A message indicating the certificate was sent.

        Raises:
            ToolError: If the user is not found.
            ToolError: If too many certificates have been issued.
        """
        airline_tools = get_airline_tools()
        return airline_tools.send_certificate(user_id, amount)

    return execute


@tool
def update_reservation_baggages() -> Tool:
    async def execute(
        reservation_id: str, total_baggages: int, nonfree_baggages: int, payment_id: str
    ) -> str:
        """
        予約の手荷物情報を更新します。

        Args:
            reservation_id: 予約ID（例: 'ZFA04Y'）
            total_baggages: 予約に含まれる手荷物の変更後の総数。
            nonfree_baggages: 予約に含まれる手荷物のうち、変更後の有料手荷物の個数。
            payment_id: ユーザープロフィールに保存されている決済ID（例: 'credit_card_7815826'、'gift_card_7815826'、'certificate_7815826'）。

        Returns:
            The updated reservation.

        Raises:
            ToolError: If the reservation is not found.
            ToolError: If the user is not found.
            ToolError: If the payment method is not found.
            ToolError: If the certificate cannot be used to update reservation.
            ToolError: If the gift card balance is not enough.
        """
        airline_tools = get_airline_tools()
        return airline_tools.update_reservation_baggages(
            reservation_id, total_baggages, nonfree_baggages, payment_id
        )

    return execute


@tool
def update_reservation_flights() -> Tool:
    async def execute(
        reservation_id: str,
        cabin: CabinClass,
        flights: list[FlightInfo | dict[str, Any]],
        payment_id: str,
    ) -> str:
        """
        予約のフライト情報を更新します。

        Args:
                reservation_id: 予約ID（例: 'ZFA04Y'）。
                cabin: 予約の座席クラス。
                flights: 新しい予約**全体**における各フライトの詳細を含むオブジェクトの配列。経路が変更されていない場合でも、配列に含める必要があります。
                payment_id: ユーザープロフィールに保存されている決済ID（例: 'credit_card_7815826'、'gift_card_7815826'、'certificate_7815826'）。

        Returns:
            The updated reservation.

        Raises:
            ToolError: If the reservation is not found.
            ToolError: If the user is not found.
            ToolError: If the payment method is not found.
            ToolError: If the certificate cannot be used to update reservation.
            ToolError: If the gift card balance is not enough.
        """
        airline_tools = get_airline_tools()
        return airline_tools.update_reservation_flights(
            reservation_id, cabin, flights, payment_id
        )

    return execute


@tool
def update_reservation_passengers() -> Tool:
    async def execute(
        reservation_id: str, passengers: list[Passenger | dict[str, Any]]
    ) -> str:
        """
        予約の乗客情報を更新します。

        Args:
            reservation_id: 予約ID（例: 'ZFA04Y'）。
            passengers: 各乗客の詳細を含むオブジェクトの配列。

        Returns:
            The updated reservation.

        Raises:
            ToolError: If the reservation is not found.
            ToolError: If the number of passengers does not match.
        """
        airline_tools = get_airline_tools()
        return airline_tools.update_reservation_passengers(reservation_id, passengers)

    return execute


@tool
def get_flight_status() -> Tool:
    async def execute(flight_number: str, date: str) -> str:
        """
        フライトの運航状況を取得します。

        Args:
            flight_number: フライト番号。
            date: フライトの日付。

        Returns:
            The status of the flight.

        Raises:
            ToolError: If the flight is not found.
        """
        airline_tools = get_airline_tools()
        return airline_tools.get_flight_status(flight_number, date)

    return execute


@tool
def calculate() -> Tool:
    async def execute(expression: str) -> str:
        """
        数式の結果を計算します。

        Args:
            expression: 計算する数式（例: '2 + 2'）。数式には数値、演算子（+, -, *, /）、括弧、スペースを含めることができます。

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
        ユーザーの問題の概要を添えて、人間のエージェントにユーザーを転送します。
        以下の条件の場合のみ転送してください：
        -  ユーザーが明示的に人間のエージェントを求めた場合
        -  ポリシーおよび利用可能なツールでは、ユーザーの問題を解決できない場合

        Args:
                summary: ユーザーの問題の概要。

        Returns:
            A message indicating the user has been transferred to a human agent.
        """  # noqa: D205 preserve formatting from tau2
        return "Transfer successful"

    return execute


all_airline_tools = [
    get_flight_status,
    update_reservation_passengers,
    update_reservation_flights,
    update_reservation_baggages,
    transfer_to_human_agents,
    send_certificate,
    search_onestop_flight,
    search_direct_flight,
    list_all_airports,
    get_user_details,
    get_reservation_details,
    cancel_reservation,
    calculate,
    book_reservation,
]

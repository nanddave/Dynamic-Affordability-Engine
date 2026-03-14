import json
from pathlib import Path

import httpx

from backend.app.models import (
    CheckoutSelection,
    CreateOrderRequest,
    CreatePaymentRequest,
    OfferDiscoveryProduct,
    OfferDiscoveryRequest,
    OfferValidationRequest,
    CardPaymentDetails,
)
from backend.app.pine_client import (
    FixturePineClient,
    LivePineClient,
    LivePineConfig,
    create_pine_client,
    normalize_offers,
)


def _offer_request(bin_number: str = "401200") -> OfferDiscoveryRequest:
    return OfferDiscoveryRequest(
        bin_number=bin_number,
        cart_total_paisa=1_800_000,
        merchant_id="demo-electronics-001",
        session_id="session-live-1",
        product_details=[
            OfferDiscoveryProduct(
                product_code="LAPTOP-123",
                product_amount=1_800_000,
            )
        ],
    )


def _selection() -> CheckoutSelection:
    return CheckoutSelection(
        offer_id="1563",
        scheme_id="63813",
        issuer_name="HDFC BANK",
        tenure_in_month=3,
        offer_type="NO_COST",
        program_type="BANK_EMI",
    )


def _validation_request() -> OfferValidationRequest:
    return OfferValidationRequest(
        session_id="session-live-1",
        merchant_id="demo-electronics-001",
        merchant_category="ELECTRONICS",
        cart_total_paisa=1_800_000,
        card_number="4012000000000000",
        selected_offer=_selection(),
        product_details=_offer_request().product_details,
    )


def _create_order_request() -> CreateOrderRequest:
    return CreateOrderRequest(
        session_id="session-live-1",
        merchant_id="demo-electronics-001",
        merchant_category="ELECTRONICS",
        cart_total_paisa=1_800_000,
        merchant_order_reference="merchant-order-1",
        customer_email="demo@example.com",
        customer_phone="9876543210",
        customer_first_name="Demo",
        customer_last_name="User",
        redirect_url="https://merchant.example.com/return",
        selected_offer=_selection(),
        product_details=_offer_request().product_details,
    )


def _create_payment_request() -> CreatePaymentRequest:
    return CreatePaymentRequest(
        session_id="session-live-1",
        merchant_id="demo-electronics-001",
        order_id="ord_123",
        redirect_url="https://merchant.example.com/return",
        customer_email="demo@example.com",
        customer_phone="9876543210",
        selected_offer=_selection(),
        payment_details=CardPaymentDetails(
            card_number="4012000000000000",
            expiry_month="12",
            expiry_year="29",
            cvv="123",
            card_holder_name="Demo User",
        ),
    )


def test_normalizes_pine_response(load_json_fixture) -> None:
    offers = normalize_offers(load_json_fixture("pine", "hdfc_success.json"))
    assert offers[0].issuer_name == "BAJAJ FINSERV"
    assert offers[0].default_rank == 1
    assert offers[1].issuer_name == "HDFC BANK"
    assert offers[1].offer_type == "NO_COST"
    assert offers[1].default_rank == 2


def test_timeout_falls_back_to_fixture() -> None:
    client = FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine", mode="live")
    result = client.fetch_offers(_offer_request("000000"))
    assert result.fallback is True
    assert result.source == "fixture"
    assert result.offers


def test_empty_offers_are_handled() -> None:
    client = FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine", mode="live")
    result = client.fetch_offers(_offer_request("888888"))
    assert result.fallback is False
    assert result.offers == []


def test_normalizes_live_offer_discovery_payload() -> None:
    offers = normalize_offers(
        {
            "issuers": [
                {
                    "name": "HDFC BANK",
                    "issuer_type": "CC_BANK",
                    "tenures": [
                        {
                            "tenure_id": "63813",
                            "tenure_value": 3,
                            "monthly_emi_amount": {"currency": "INR", "value": 400000},
                            "auth_amount": {"currency": "INR", "value": 1200000},
                            "discount": {},
                            "emi_type": "NO_COST",
                            "issuer_offer_parameters": [
                                {
                                    "offer_id": "1563",
                                    "offer_parameter_id": "63813",
                                    "program_type": "BANK_EMI",
                                }
                            ],
                        }
                    ],
                }
            ]
        }
    )

    assert offers[0].issuer_name == "HDFC BANK"
    assert offers[0].offer_type == "NO_COST"
    assert offers[0].scheme_id == "63813"
    assert offers[0].program_type == "BANK_EMI"


def test_create_pine_client_prefers_live_when_env_is_complete() -> None:
    client = create_pine_client(
        env_values={
            "PINE_ENV": "uat",
            "PINE_CLIENT_ID": "client-id",
            "PINE_CLIENT_SECRET": "client-secret",
            "PINE_MERCHANT_ID": "merchant-id",
        },
        fixture_dir=Path(__file__).resolve().parent / "fixtures" / "pine",
    )

    assert isinstance(client, LivePineClient)
    assert client.mode == "live"


def test_live_client_builds_auth_and_discovery_requests() -> None:
    captured_requests: list[tuple[str, dict]] = []
    captured_headers: list[tuple[str, httpx.Headers]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = {}
        if request.content:
            payload = json.loads(request.content.decode())
        captured_requests.append((request.url.path, payload))
        captured_headers.append((request.url.path, request.headers))
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "token-123", "expires_in": 3600})
        return httpx.Response(
            200,
            json={
                "issuers": [
                    {
                        "name": "HDFC BANK",
                        "issuer_type": "CC_BANK",
                        "tenures": [
                            {
                                "tenure_id": "63813",
                                "tenure_value": 3,
                                "monthly_emi_amount": {"currency": "INR", "value": 400000},
                                "auth_amount": {"currency": "INR", "value": 1200000},
                                "discount": {},
                                "emi_type": "STANDARD",
                                "issuer_offer_parameters": [
                                    {
                                        "offer_id": "1563",
                                        "offer_parameter_id": "63813",
                                        "program_type": "BANK_EMI",
                                    }
                                ],
                            }
                        ],
                    }
                ]
            },
        )

    live_client = LivePineClient(
        config=LivePineConfig(
            env="uat",
            client_id="client-id",
            client_secret="client-secret",
            merchant_id="merchant-id",
            auth_url="https://pluraluat.v2.pinepg.in/api/auth/v1/token",
            offer_discovery_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/discovery",
            offer_validation_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/validation",
            order_url="https://pluraluat.v2.pinepg.in/api/orders/v1/order",
            payment_url="https://pluraluat.v2.pinepg.in/api/payments/v1/payment",
            order_status_url_template="https://pluraluat.v2.pinepg.in/api/orders/v1/order/{order_id}",
            timeout_seconds=1.0,
        ),
        fallback_client=FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine"),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = live_client.fetch_offers(_offer_request("401200"))

    assert result.source == "live"
    assert result.fallback is False
    assert result.offers[0].issuer_name == "HDFC BANK"
    assert captured_requests[0][0] == "/api/auth/v1/token"
    assert captured_requests[0][1]["grant_type"] == "client_credentials"
    assert "Request-ID" in captured_headers[0][1]
    assert "Request-Timestamp" in captured_headers[0][1]
    assert captured_requests[1][0] == "/api/affordability/v1/offer/discovery"
    assert captured_requests[1][1]["order_amount"]["value"] == 1_800_000
    assert captured_requests[1][1]["issuer"]["bin"] == "40120000"
    assert captured_requests[1][1]["payment_option"]["card_details"]["card_number"] == "4012000000000000"
    assert captured_requests[1][1]["product_details"][0]["product_code"] == "LAPTOP-123"


def test_live_client_falls_back_to_matching_fixture_on_auth_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_client"})

    live_client = LivePineClient(
        config=LivePineConfig(
            env="uat",
            client_id="client-id",
            client_secret="client-secret",
            merchant_id="merchant-id",
            auth_url="https://pluraluat.v2.pinepg.in/api/auth/v1/token",
            offer_discovery_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/discovery",
            offer_validation_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/validation",
            order_url="https://pluraluat.v2.pinepg.in/api/orders/v1/order",
            payment_url="https://pluraluat.v2.pinepg.in/api/payments/v1/payment",
            order_status_url_template="https://pluraluat.v2.pinepg.in/api/orders/v1/order/{order_id}",
            timeout_seconds=1.0,
        ),
        fallback_client=FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine"),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = live_client.fetch_offers(_offer_request("437551"))

    assert result.source == "fixture"
    assert result.fallback is True
    assert result.reason == "auth_failed"
    assert result.offers[0].issuer_name == "ICICI BANK"


def test_live_client_marks_connect_failures_explicitly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network blocked", request=request)

    live_client = LivePineClient(
        config=LivePineConfig(
            env="uat",
            client_id="client-id",
            client_secret="client-secret",
            merchant_id="merchant-id",
            auth_url="https://pluraluat.v2.pinepg.in/api/auth/v1/token",
            offer_discovery_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/discovery",
            offer_validation_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/validation",
            order_url="https://pluraluat.v2.pinepg.in/api/orders/v1/order",
            payment_url="https://pluraluat.v2.pinepg.in/api/payments/v1/payment",
            order_status_url_template="https://pluraluat.v2.pinepg.in/api/orders/v1/order/{order_id}",
            timeout_seconds=1.0,
        ),
        fallback_client=FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine"),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = live_client.fetch_offers(_offer_request("401200"))

    assert result.source == "fixture"
    assert result.fallback is True
    assert result.reason == "live_connect_error"


def test_live_client_builds_offer_validation_order_payment_and_get_order_requests() -> None:
    captured_requests: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = {}
        if request.content:
            payload = json.loads(request.content.decode())
        captured_requests.append((f"{request.method} {request.url.path}", payload))
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "token-123", "expires_in": 3600})
        if request.url.path.endswith("/offer/validation"):
            return httpx.Response(200, json={"eligible": True, "message": "Offer validated"})
        if request.url.path.endswith("/order") and request.method == "POST":
            return httpx.Response(200, json={"order_id": "ord_123", "status": "CREATED"})
        if request.url.path.endswith("/payment"):
            return httpx.Response(
                200,
                json={
                    "order_id": "ord_123",
                    "status": "PENDING_PAYMENT",
                    "id": "pay_123",
                    "payment_method": {
                        "card": {
                            "tokenized_data": {
                                "challenge_url": "https://issuer.example.com/challenge"
                            }
                        }
                    },
                },
            )
        return httpx.Response(
            200,
            json={
                "order_id": "ord_123",
                "order_status": "AUTHORIZED",
                "payments": [{"id": "pay_123", "status": "AUTHORIZED"}],
            },
        )

    live_client = LivePineClient(
        config=LivePineConfig(
            env="uat",
            client_id="client-id",
            client_secret="client-secret",
            merchant_id="merchant-id",
            auth_url="https://pluraluat.v2.pinepg.in/api/auth/v1/token",
            offer_discovery_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/discovery",
            offer_validation_url="https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/validation",
            order_url="https://pluraluat.v2.pinepg.in/api/orders/v1/order",
            payment_url="https://pluraluat.v2.pinepg.in/api/payments/v1/payment",
            order_status_url_template="https://pluraluat.v2.pinepg.in/api/orders/v1/order/{order_id}",
            timeout_seconds=1.0,
        ),
        fallback_client=FixturePineClient(Path(__file__).resolve().parent / "fixtures" / "pine"),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    validation = live_client.validate_offer(_validation_request())
    order = live_client.create_order(_create_order_request())
    payment = live_client.create_payment(_create_payment_request())
    refreshed = live_client.get_order(
        "ord_123",
        session_id="session-live-1",
        merchant_order_reference="merchant-order-1",
        selected_offer=_selection(),
    )

    assert validation.eligible is True
    assert validation.message == "Offer validated"
    assert order.order_id == "ord_123"
    assert order.status == "CREATED"
    assert payment.payment_id == "pay_123"
    assert payment.challenge_url == "https://issuer.example.com/challenge"
    assert refreshed.status == "AUTHORIZED"
    assert refreshed.payment_status == "AUTHORIZED"
    assert captured_requests[1][0] == "POST /api/affordability/v1/offer/validation"
    assert captured_requests[1][1]["offer_data"][0]["offer_parameter_id"] == "63813"
    assert captured_requests[2][0] == "POST /api/orders/v1/order"
    assert captured_requests[2][1]["merchant_order_reference"] == "merchant-order-1"
    assert captured_requests[3][0] == "POST /api/payments/v1/payment"
    assert captured_requests[3][1]["payment_method"]["card"]["registered_mobile_number"] == "9876543210"
    assert captured_requests[4][0] == "GET /api/orders/v1/order/ord_123"

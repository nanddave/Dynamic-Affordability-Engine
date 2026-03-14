import hashlib
import hmac

from fastapi.testclient import TestClient

from backend.app.main import create_app


def _selected_offer() -> dict:
    return {
        "offer_id": "1563",
        "scheme_id": "63813",
        "issuer_name": "HDFC BANK",
        "tenure_in_month": 3,
        "offer_type": "NO_COST",
        "program_type": "BANK_EMI",
    }


def _product_details() -> list[dict]:
    return [{"product_code": "LAPTOP-123", "product_amount": 1_800_000}]


def test_checkout_validate_offer(client) -> None:
    response = client.post(
        "/api/checkout/validate-offer",
        json={
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "cart_total_paisa": 1_800_000,
            "card_number": "4012000000000000",
            "product_details": _product_details(),
            "selected_offer": _selected_offer(),
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["eligible"] is True
    assert body["fallback"] is False
    assert body["source"] == "live"


def test_checkout_create_order_payment_and_status(client, store) -> None:
    order_response = client.post(
        "/api/checkout/create-order",
        json={
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "cart_total_paisa": 1_800_000,
            "merchant_order_reference": "merchant-order-1",
            "redirect_url": "https://merchant.example.com/return",
            "customer": {
                "email": "demo@example.com",
                "phone": "9876543210",
                "first_name": "Demo",
                "last_name": "User",
            },
            "product_details": _product_details(),
            "selected_offer": _selected_offer(),
        },
    )
    order_body = order_response.json()
    assert order_response.status_code == 200
    assert order_body["order_id"] == "fixture-order-session-1"
    assert order_body["status"] == "CREATED"

    payment_response = client.post(
        "/api/checkout/create-payment",
        json={
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "order_id": order_body["order_id"],
            "redirect_url": "https://merchant.example.com/return",
            "customer": {
                "email": "demo@example.com",
                "phone": "9876543210",
                "first_name": "Demo",
                "last_name": "User",
            },
            "payment_details": {
                "card_number": "4012000000000000",
                "expiry_month": "12",
                "expiry_year": "29",
                "cvv": "123",
                "card_holder_name": "Demo User",
            },
            "selected_offer": _selected_offer(),
        },
    )
    payment_body = payment_response.json()
    assert payment_response.status_code == 200
    assert payment_body["payment_id"] == "fixture-payment-session-1"
    assert payment_body["challenge_url"] == "https://demo.pinelabs.local/challenge/fixture-order-session-1"

    get_order_response = client.get(f"/api/checkout/orders/{order_body['order_id']}")
    get_order_body = get_order_response.json()
    assert get_order_response.status_code == 200
    assert get_order_body["status"] == "PENDING_PAYMENT"
    assert store.get_checkout_order(order_body["order_id"]) is not None


def test_pine_webhook_verifies_signature_and_updates_order(store, bin_lookup, pine_client) -> None:
    app = create_app(
        store=store,
        bin_lookup=bin_lookup,
        pine_client=pine_client,
        env_values={
            "PINE_ENV": "fixture",
            "PINE_WEBHOOK_SECRET": "demo-secret",
            "PINE_WEBHOOK_SIGNATURE_HEADER": "x-verify",
        },
    )
    client = TestClient(app)

    client.post(
        "/api/checkout/create-order",
        json={
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "cart_total_paisa": 1_800_000,
            "merchant_order_reference": "merchant-order-1",
            "customer": {
                "email": "demo@example.com",
                "phone": "9876543210",
                "first_name": "Demo",
            },
            "product_details": _product_details(),
            "selected_offer": _selected_offer(),
        },
    )

    payload = b'{"event":"payment.updated","order_id":"fixture-order-session-1","status":"CAPTURED"}'
    signature = hmac.new(b"demo-secret", payload, hashlib.sha256).hexdigest()
    response = client.post(
        "/api/webhooks/pine",
        content=payload,
        headers={"x-verify": signature, "Content-Type": "application/json"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["verified"] is True
    assert store.get_checkout_order("fixture-order-session-1").status == "CAPTURED"

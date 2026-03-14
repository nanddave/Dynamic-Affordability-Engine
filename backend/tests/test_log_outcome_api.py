def _rank_payload() -> dict:
    return {
        "bin": "401200",
        "cart_total_paisa": 1_800_000,
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "device_type": "DESKTOP",
        "hour_of_day": 13,
        "product_details": [{"product_code": "LAPTOP-123", "product_amount": 1_800_000}],
        "session_id": "session-1",
    }


def test_accepts_valid_emi_outcome(client) -> None:
    client.post("/api/rank-offers", json=_rank_payload())
    response = client.post(
        "/api/log-outcome",
        json={
            "session_id": "session-1",
            "offer_selected_rank": 1,
            "offer_selected_issuer": "HDFC BANK",
            "offer_selected_tenure": 6,
            "payment_method_used": "EMI",
        },
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_accepts_full_and_abandoned_outcomes(client) -> None:
    client.post("/api/rank-offers", json=_rank_payload())
    full = client.post(
        "/api/log-outcome",
        json={
            "session_id": "session-1",
            "offer_selected_rank": None,
            "offer_selected_issuer": None,
            "offer_selected_tenure": None,
            "payment_method_used": "FULL",
        },
    )
    abandoned = client.post(
        "/api/log-outcome",
        json={
            "session_id": "session-1",
            "offer_selected_rank": None,
            "offer_selected_issuer": None,
            "offer_selected_tenure": None,
            "payment_method_used": "ABANDONED",
        },
    )
    assert full.status_code == 200
    assert abandoned.status_code == 200


def test_write_failures_do_not_break_endpoint(client, store) -> None:
    client.post("/api/rank-offers", json=_rank_payload())
    store.fail_on_outcome = True
    response = client.post(
        "/api/log-outcome",
        json={
            "session_id": "session-1",
            "offer_selected_rank": None,
            "offer_selected_issuer": None,
            "offer_selected_tenure": None,
            "payment_method_used": "FULL",
        },
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True}

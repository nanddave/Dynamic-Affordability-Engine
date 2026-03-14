def _payload(bin_number: str = "401200", *, hour_of_day: int = 14) -> dict:
    return {
        "bin": bin_number,
        "cart_total_paisa": 1_800_000,
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "device_type": "DESKTOP",
        "hour_of_day": hour_of_day,
        "product_details": [{"product_code": "LAPTOP-123", "product_amount": 1_800_000}],
        "session_id": "session-1",
    }


def test_rank_offers_success_shape(client) -> None:
    response = client.post("/api/rank-offers", json=_payload())
    body = response.json()
    assert response.status_code == 200
    assert body["session_id"] == "session-1"
    assert body["ranked_offers"][0]["issuer_name"] == "HDFC BANK"
    assert len(body["top_recommendations"]) <= 3
    assert body["all_emi_options"]
    assert body["card_context"]["bank_name"] == "HDFC BANK"
    assert body["fallback"] is False
    assert body["fallback_reason"] is None
    assert body["source"] == "live"
    assert body["hour_of_day"] == 14
    assert body["llm_invoked"] is False


def test_rank_offers_keeps_default_catalog_for_before_vs_after_views(client) -> None:
    response = client.post("/api/rank-offers", json=_payload())
    body = response.json()

    assert response.status_code == 200
    assert body["ranked_offers"][0]["issuer_name"] == "HDFC BANK"
    assert body["ranked_offers"][0]["default_rank"] == 3
    assert body["all_emi_options"][0]["issuer_name"] == "BAJAJ FINSERV"
    assert body["all_emi_options"][0]["default_rank"] == 1
    assert body["all_emi_options"][0]["personalized_rank"] is None


def test_v1_rank_offers_alias_matches_api_contract(client) -> None:
    response = client.post("/v1/rank-offers", json=_payload("437551", hour_of_day=9))
    body = response.json()

    assert response.status_code == 200
    assert body["card_context"]["bank_name"] == "ICICI BANK"
    assert body["hour_of_day"] == 9


def test_timeout_fallback_response_shape(client) -> None:
    response = client.post("/api/rank-offers", json=_payload("000000"))
    body = response.json()
    assert response.status_code == 200
    assert body["fallback"] is True
    assert body["source"] == "fixture"
    assert body["ranked_offers"]


def test_empty_offers_are_safe(client) -> None:
    response = client.post("/api/rank-offers", json=_payload("888888"))
    body = response.json()
    assert response.status_code == 200
    assert body["ranked_offers"] == []
    assert body["top_recommendations"] == []
    assert body["all_emi_options"] == []


def test_invalid_payload_is_rejected(client) -> None:
    response = client.post("/api/rank-offers", json={"bin": "123"})
    assert response.status_code == 422


def test_shared_timeout_budget_keeps_response_renderable(store, bin_lookup, pine_client) -> None:
    import time

    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    class SlowPineClient:
        mode = "live"

        def fetch_offers(self, offer_request):
            time.sleep(0.15)
            return pine_client.fetch_offers(offer_request)

        def fallback_fetch_offers(self, *, reason: str, offer_request=None):
            return pine_client.fallback_fetch_offers(reason=reason, offer_request=offer_request)

    client = TestClient(
        create_app(
            store=store,
            bin_lookup=bin_lookup,
            pine_client=SlowPineClient(),
            timeout_budget_ms=40,
        )
    )

    response = client.post("/api/rank-offers", json=_payload())
    body = response.json()

    assert response.status_code == 200
    assert body["fallback"] is True
    assert body["source"] == "fixture"
    assert body["ranked_offers"]

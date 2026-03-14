def _rank_payload(session_id: str, bin_number: str, hour_of_day: int) -> dict:
    return {
        "bin": bin_number,
        "cart_total_paisa": 1_800_000,
        "merchant_id": "demo-electronics-001",
        "merchant_category": "ELECTRONICS",
        "device_type": "DESKTOP",
        "hour_of_day": hour_of_day,
        "product_details": [{"product_code": "LAPTOP-123", "product_amount": 1_800_000}],
        "session_id": session_id,
    }


def test_analytics_summary_returns_seeded_metrics(client, store) -> None:
    client.post("/api/rank-offers", json=_rank_payload("session-1", "401200", 11))
    store.create_session(
        {
            "session_id": "session-2",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "bin_prefix": "437551",
            "bank_name": "ICICI BANK",
            "card_type": "CREDIT",
            "card_tier": "GOLD",
            "cart_total_paisa": 1_800_000,
            "device_type": "DESKTOP",
            "hour_of_day": 19,
            "ranked_offers": [{"issuer_name": "ICICI BANK", "rank": 1, "score": 92.25}],
            "fallback_mode": True,
            "llm_invoked": True,
            "llm_reasoning": "Near-tie resolved in favor of the lower monthly payment.",
        }
    )
    store.log_outcome(
        {
            "session_id": "session-1",
            "offer_selected_rank": 1,
            "offer_selected_issuer": "HDFC BANK",
            "offer_selected_tenure": 6,
            "payment_method_used": "EMI",
        }
    )

    response = client.get("/api/analytics/summary")
    body = response.json()

    assert response.status_code == 200
    assert body["total_sessions"] == 2
    assert body["emi_conversion_rate"] == 0.5
    assert body["fallback_rate"] == 0.5
    assert body["avg_score_rank1"] == 93.88
    assert body["llm_invocation_rate"] == 0.5
    assert body["period_days"] == 1
    assert body["before_after_benchmark"] == {
        "personalized_emi_rate": 0.5,
        "default_order_emi_rate": 0.0,
        "uplift_rate": 0.5,
        "switched_offer_rate": 1.0,
        "sample_size": 1,
    }
    assert body["recent_sessions"][0]["llm_invoked"] is True
    assert body["sample_reasonings"]

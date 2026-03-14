from backend.app.models import HistoricalRate


def test_session_and_outcome_persistence(store) -> None:
    store.create_session(
        {
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "bin_prefix": "401200",
            "bank_name": "HDFC BANK",
            "card_type": "CREDIT",
            "card_tier": "PREMIUM",
            "cart_total_paisa": 1_800_000,
            "device_type": "DESKTOP",
            "hour_of_day": 14,
            "ranked_offers": [{"issuer_name": "HDFC BANK", "tenure_in_month": 6, "rank": 1, "default_rank": 2}],
            "fallback_mode": False,
            "llm_invoked": False,
            "llm_reasoning": "Preferred HDFC no-cost plan",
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

    summary = store.get_analytics_summary()
    assert summary["total_sessions"] == 1
    assert summary["emi_conversion_rate"] == 1.0
    assert summary["top_converting_offer"] == {"issuer": "HDFC BANK", "tenure": 6}
    assert summary["sample_reasonings"] == ["Preferred HDFC no-cost plan"]
    assert summary["avg_score_rank1"] == 0.0
    assert summary["llm_invocation_rate"] == 0.0
    assert summary["period_days"] == 1
    assert summary["before_after_benchmark"] == {
        "personalized_emi_rate": 1.0,
        "default_order_emi_rate": 0.0,
        "uplift_rate": 1.0,
        "switched_offer_rate": 1.0,
        "sample_size": 1,
    }


def test_historical_rates_query(store) -> None:
    store.seed_historical_rates(
        [
            HistoricalRate(
                bin_prefix="4012",
                bank_name="HDFC BANK",
                merchant_category="ELECTRONICS",
                tenure_in_month=6,
                conversion_rate=0.7,
            ),
            HistoricalRate(
                bin_prefix="4012",
                bank_name="HDFC BANK",
                merchant_category="JEWELLERY",
                tenure_in_month=12,
                conversion_rate=0.62,
            )
        ]
    )
    rows = store.get_historical_rates("401200", "ELECTRONICS")
    assert len(rows) == 1
    assert rows[0].conversion_rate == 0.7
    jewellery_rows = store.get_historical_rates("401200", "JEWELLERY")
    assert len(jewellery_rows) == 1
    assert jewellery_rows[0].tenure_in_month == 12


def test_create_session_updates_existing_session_id(store) -> None:
    store.create_session(
        {
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "bin_prefix": "401200",
            "bank_name": "HDFC BANK",
            "card_type": "CREDIT",
            "card_tier": "PREMIUM",
            "cart_total_paisa": 1_800_000,
            "device_type": "DESKTOP",
            "hour_of_day": 10,
            "ranked_offers": [{"issuer_name": "HDFC BANK", "rank": 1, "score": 95.5}],
            "fallback_mode": False,
            "llm_invoked": False,
            "llm_reasoning": "Initial ranking",
        }
    )
    store.create_session(
        {
            "session_id": "session-1",
            "merchant_id": "demo-electronics-001",
            "merchant_category": "ELECTRONICS",
            "bin_prefix": "437551",
            "bank_name": "ICICI BANK",
            "card_type": "CREDIT",
            "card_tier": "CLASSIC",
            "cart_total_paisa": 1_800_000,
            "device_type": "DESKTOP",
            "hour_of_day": 21,
            "ranked_offers": [{"issuer_name": "ICICI BANK", "rank": 1, "score": 88.5}],
            "fallback_mode": True,
            "llm_invoked": True,
            "llm_reasoning": "Updated ranking",
        }
    )

    summary = store.get_analytics_summary()
    assert summary["total_sessions"] == 1
    assert summary["fallback_rate"] == 1.0
    assert summary["sample_reasonings"] == ["Updated ranking"]
    assert summary["avg_score_rank1"] == 88.5
    assert summary["llm_invocation_rate"] == 1.0
    assert summary["period_days"] == 1
    assert summary["recent_sessions"][0]["bank_name"] == "ICICI BANK"
    assert summary["recent_sessions"][0]["hour_of_day"] == 21
    assert summary["recent_sessions"][0]["llm_invoked"] is True
    assert summary["recent_sessions"][0]["ranked_offers"] == [{"issuer_name": "ICICI BANK", "rank": 1, "score": 88.5}]

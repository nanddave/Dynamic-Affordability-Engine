from backend.app.models import CardInfo, Offer, RankingContext
from backend.app import scoring
from backend.app.scoring import _preferred_tenure, rank_offers, rank_offers_with_metadata


def _context(
    bin_lookup,
    load_json_fixture,
    *,
    bin_number: str,
    cart_total_paisa: int = 1_800_000,
    merchant_category: str = "ELECTRONICS",
) -> RankingContext:
    from backend.app.models import HistoricalRate
    from backend.app.pine_client import normalize_offers

    fixture_name = {
        "401200": "hdfc_success.json",
        "512345": "icici_success.json",
        "437551": "icici_success.json",
        "411111": "axis_success.json",
        "999999": "hdfc_success.json",
    }[bin_number]
    offers = normalize_offers(load_json_fixture("pine", fixture_name))
    historical = [
        HistoricalRate(**row)
        for row in load_json_fixture("scoring", "historical_rates.json")
        if row["merchant_category"] == merchant_category
    ]
    return RankingContext(
        bin_number=bin_number,
        card_info=bin_lookup.resolve(bin_number),
        cart_total_paisa=cart_total_paisa,
        merchant_id="demo-electronics-001",
        merchant_category=merchant_category,
        device_type="DESKTOP",
        available_offers=offers,
        historical_rates=historical,
        session_id="session-1",
    )


def test_hdfc_no_cost_six_month_offer_ranks_first(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="401200"))
    assert ranked[0].issuer_name == "HDFC BANK"
    assert ranked[0].tenure_in_month == 6
    assert ranked[0].no_cost_emi is True


def test_icici_offer_rises_to_top_for_icici_card(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="512345"))
    assert ranked[0].issuer_name == "ICICI BANK"
    assert all(offer.issuer_name == "ICICI BANK" for offer in ranked)


def test_prd_icici_bin_437551_ranks_icici_offer_first(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="437551"))
    assert ranked[0].issuer_name == "ICICI BANK"
    assert ranked[0].tenure_in_month == 6
    assert all(offer.issuer_name == "ICICI BANK" for offer in ranked)


def test_debit_ineligible_offers_are_removed(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="411111"))
    assert ranked
    assert all(offer.issuer_name == "AXIS BANK" for offer in ranked)
    assert all(offer.tenure_in_month != 12 for offer in ranked)


def test_unknown_bin_skips_bank_filter(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="999999"))
    assert len(ranked) > 1
    assert {offer.issuer_name for offer in ranked} == {"HDFC BANK", "BAJAJ FINSERV"}


def test_min_amount_filter_removes_ineligible_offer(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(_context(bin_lookup, load_json_fixture, bin_number="401200", cart_total_paisa=700_000))
    assert all(offer.tenure_in_month != 12 for offer in ranked)
    assert ranked[0].tenure_in_month == 3


def test_tie_behavior_is_deterministic(bin_lookup, load_json_fixture) -> None:
    context = _context(bin_lookup, load_json_fixture, bin_number="401200")
    ranked = rank_offers(context)
    sorted_again = rank_offers(context)
    assert [offer.offer_id for offer in ranked] == [offer.offer_id for offer in sorted_again]


def test_preferred_tenure_boundary_matches_prd() -> None:
    assert _preferred_tenure(3_000_000) == 12
    assert _preferred_tenure(3_000_001) == 12


def test_jewellery_category_boosts_hdfc_twelve_month_historical_signal(bin_lookup, load_json_fixture) -> None:
    ranked = rank_offers(
        _context(
            bin_lookup,
            load_json_fixture,
            bin_number="401200",
            cart_total_paisa=1_800_000,
            merchant_category="JEWELLERY",
        )
    )

    six_month = next(offer for offer in ranked if offer.issuer_name == "HDFC BANK" and offer.tenure_in_month == 6)
    twelve_month = next(offer for offer in ranked if offer.issuer_name == "HDFC BANK" and offer.tenure_in_month == 12)

    assert twelve_month.score_breakdown["historical_rate"] > six_month.score_breakdown["historical_rate"]
    assert twelve_month.score_breakdown["historical_rate"] == 9.3


def test_fixture_default_order_keeps_bajaj_first_before_personalization(bin_lookup, load_json_fixture) -> None:
    context = _context(bin_lookup, load_json_fixture, bin_number="401200")

    default_sorted = sorted(context.available_offers, key=lambda offer: offer.default_rank)
    ranked = rank_offers(context)

    assert default_sorted[0].issuer_name == "BAJAJ FINSERV"
    assert ranked[0].issuer_name == "HDFC BANK"


def test_llm_tie_break_metadata_is_returned_for_near_tie() -> None:
    context = RankingContext(
        bin_number="401200",
        card_info=CardInfo(
            bank_name="HDFC BANK",
            card_type="CREDIT",
            card_tier="PREMIUM",
            card_network="VISA",
        ),
        cart_total_paisa=3_500_000,
        merchant_id="demo-electronics-001",
        merchant_category="ELECTRONICS",
        device_type="DESKTOP",
        available_offers=[
            Offer(
                offer_id="hdfc-3-no-cost",
                issuer_name="HDFC BANK",
                tenure_in_month=3,
                monthly_installment=600_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="NO_COST",
                scheme_id="SCH-HDFC-3-NC",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=1,
            ),
            Offer(
                offer_id="hdfc-12-standard",
                issuer_name="HDFC BANK",
                tenure_in_month=12,
                monthly_installment=165_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="STANDARD",
                scheme_id="SCH-HDFC-12-STD",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=2,
            ),
        ],
        historical_rates=[],
        session_id="session-1",
        hour_of_day=22,
    )

    result = rank_offers_with_metadata(context, llm_enabled=True)

    assert result.llm_invoked is True
    assert result.offers[0].offer_id == "hdfc-12-standard"
    assert "near-tie" in result.llm_reasoning.lower()


def test_llm_tie_break_uses_openai_response_when_available(monkeypatch) -> None:
    class FakeResponses:
        @staticmethod
        def create(**kwargs):
            class FakeResponse:
                output_text = (
                    '{"winner_offer_id":"hdfc-3-no-cost","reasoning":"OpenAI preferred the shorter no-cost plan for this medium cart."}'
                )

            assert kwargs["model"] == scoring.OPENAI_TIEBREAK_MODEL
            return FakeResponse()

    class FakeClient:
        responses = FakeResponses()

    context = RankingContext(
        bin_number="401200",
        card_info=CardInfo(
            bank_name="HDFC BANK",
            card_type="CREDIT",
            card_tier="PREMIUM",
            card_network="VISA",
        ),
        cart_total_paisa=3_500_000,
        merchant_id="demo-electronics-001",
        merchant_category="ELECTRONICS",
        device_type="DESKTOP",
        available_offers=[
            Offer(
                offer_id="hdfc-12-standard",
                issuer_name="HDFC BANK",
                tenure_in_month=12,
                monthly_installment=165_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="STANDARD",
                scheme_id="SCH-HDFC-12-STD",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=1,
            ),
            Offer(
                offer_id="hdfc-3-no-cost",
                issuer_name="HDFC BANK",
                tenure_in_month=3,
                monthly_installment=600_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="NO_COST",
                scheme_id="SCH-HDFC-3-NC",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=2,
            ),
        ],
        historical_rates=[],
        session_id="session-1",
        hour_of_day=14,
    )

    monkeypatch.setattr(scoring, "_openai_api_key", lambda: "test-key")
    monkeypatch.setattr(scoring, "_build_openai_client", lambda api_key: FakeClient())

    result = rank_offers_with_metadata(context, llm_enabled=True)

    assert result.llm_invoked is True
    assert result.offers[0].offer_id == "hdfc-3-no-cost"
    assert result.llm_reasoning == "OpenAI preferred the shorter no-cost plan for this medium cart."


def test_llm_tie_break_falls_back_to_stub_on_llm_error(monkeypatch) -> None:
    class BrokenClient:
        class responses:
            @staticmethod
            def create(**kwargs):
                raise RuntimeError("openai unavailable")

    context = RankingContext(
        bin_number="401200",
        card_info=CardInfo(
            bank_name="HDFC BANK",
            card_type="CREDIT",
            card_tier="PREMIUM",
            card_network="VISA",
        ),
        cart_total_paisa=3_500_000,
        merchant_id="demo-electronics-001",
        merchant_category="ELECTRONICS",
        device_type="DESKTOP",
        available_offers=[
            Offer(
                offer_id="hdfc-3-no-cost",
                issuer_name="HDFC BANK",
                tenure_in_month=3,
                monthly_installment=600_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="NO_COST",
                scheme_id="SCH-HDFC-3-NC",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=1,
            ),
            Offer(
                offer_id="hdfc-12-standard",
                issuer_name="HDFC BANK",
                tenure_in_month=12,
                monthly_installment=165_000,
                is_debit_emi_issuer=False,
                min_amount_paisa=500_000,
                offer_type="STANDARD",
                scheme_id="SCH-HDFC-12-STD",
                program_type="EMI",
                brand_offer=False,
                raw={},
                default_rank=2,
            ),
        ],
        historical_rates=[],
        session_id="session-1",
        hour_of_day=22,
    )

    monkeypatch.setattr(scoring, "_openai_api_key", lambda: "test-key")
    monkeypatch.setattr(scoring, "_build_openai_client", lambda api_key: BrokenClient())

    result = rank_offers_with_metadata(context, llm_enabled=True)

    assert result.llm_invoked is True
    assert result.offers[0].offer_id == "hdfc-12-standard"
    assert "near-tie" in result.llm_reasoning.lower()

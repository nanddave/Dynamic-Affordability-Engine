from backend.app.bin_lookup import UNKNOWN_CARD


def test_resolves_known_bin(bin_lookup) -> None:
    card = bin_lookup.resolve("401200")
    assert card.bank_name == "HDFC BANK"
    assert card.card_type == "CREDIT"
    assert card.card_tier == "PREMIUM"


def test_returns_unknown_for_missing_bin(bin_lookup) -> None:
    assert bin_lookup.resolve("999999") == UNKNOWN_CARD

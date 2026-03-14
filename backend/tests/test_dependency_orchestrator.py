from __future__ import annotations

import time
from pathlib import Path

from backend.app.models import HistoricalRate
from backend.app.bin_lookup import BinLookup
from backend.app.models import OfferDiscoveryProduct, OfferDiscoveryRequest
from backend.app.orchestration import RankingDependencyOrchestrator
from backend.app.pine_client import FixturePineClient
from backend.app.store import SessionStore


class DelayedBinLookup:
    def __init__(self, base_lookup: BinLookup, delay_seconds: float) -> None:
        self.base_lookup = base_lookup
        self.delay_seconds = delay_seconds

    def resolve(self, bin_number: str):
        time.sleep(self.delay_seconds)
        return self.base_lookup.resolve(bin_number)


class DelayedPineClient:
    def __init__(self, base_client: FixturePineClient, delay_seconds: float) -> None:
        self.base_client = base_client
        self.delay_seconds = delay_seconds

    def fetch_offers(self, offer_request: OfferDiscoveryRequest):
        time.sleep(self.delay_seconds)
        return self.base_client.fetch_offers(offer_request)

    def fallback_fetch_offers(self, *, reason: str, offer_request: OfferDiscoveryRequest | None = None):
        return self.base_client.fallback_fetch_offers(reason=reason, offer_request=offer_request)


def _offer_request(bin_number: str = "401200") -> OfferDiscoveryRequest:
    return OfferDiscoveryRequest(
        bin_number=bin_number,
        cart_total_paisa=1_800_000,
        merchant_id="demo-electronics-001",
        session_id="orchestrator-session",
        product_details=[
            OfferDiscoveryProduct(
                product_code="LAPTOP-123",
                product_amount=1_800_000,
            )
        ],
    )


class DelayedStore(SessionStore):
    def __init__(self, db_path: Path, delay_seconds: float) -> None:
        self.delay_seconds = delay_seconds
        super().__init__(db_path)

    def get_historical_rates(self, bin_prefix: str, merchant_category: str):
        time.sleep(self.delay_seconds)
        return super().get_historical_rates(bin_prefix, merchant_category)


def _seed_rates(store: SessionStore, load_json_fixture) -> None:
    store.seed_historical_rates(
        [HistoricalRate(**row) for row in load_json_fixture("scoring", "historical_rates.json")]
    )


def test_parallel_dependency_resolution_is_faster_than_serial(
    tmp_path, bin_lookup, pine_client, load_json_fixture
) -> None:
    delayed_store = DelayedStore(tmp_path / "parallel.sqlite3", delay_seconds=0.05)
    _seed_rates(delayed_store, load_json_fixture)
    orchestrator = RankingDependencyOrchestrator(
        bin_lookup=DelayedBinLookup(bin_lookup, delay_seconds=0.05),
        pine_client=DelayedPineClient(pine_client, delay_seconds=0.05),
        session_store=delayed_store,
        timeout_budget_ms=300,
    )

    started_at = time.perf_counter()
    resolved = orchestrator.resolve(
        bin_number="401200",
        merchant_category="ELECTRONICS",
        offer_request=_offer_request("401200"),
    )
    elapsed = time.perf_counter() - started_at

    assert elapsed < 0.12
    assert resolved.card_info.bank_name == "HDFC BANK"
    assert resolved.fetch_result.fallback is False
    assert resolved.historical_rates


def test_shared_timeout_budget_falls_back_safely(tmp_path, bin_lookup, pine_client, load_json_fixture) -> None:
    delayed_store = DelayedStore(tmp_path / "timeout.sqlite3", delay_seconds=0.0)
    _seed_rates(delayed_store, load_json_fixture)
    orchestrator = RankingDependencyOrchestrator(
        bin_lookup=bin_lookup,
        pine_client=DelayedPineClient(pine_client, delay_seconds=0.15),
        session_store=delayed_store,
        timeout_budget_ms=40,
    )

    resolved = orchestrator.resolve(
        bin_number="401200",
        merchant_category="ELECTRONICS",
        offer_request=_offer_request("401200"),
    )

    assert resolved.card_info.bank_name == "HDFC BANK"
    assert resolved.fetch_result.fallback is True
    assert resolved.fetch_result.source == "fixture"
    assert resolved.fetch_result.reason == "shared_timeout"
    assert resolved.fetch_result.offers

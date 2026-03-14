from __future__ import annotations

import concurrent.futures
import time
from dataclasses import dataclass

from backend.app.bin_lookup import UNKNOWN_CARD, BinLookup
from backend.app.models import CardInfo, FetchResult, HistoricalRate, OfferDiscoveryRequest
from backend.app.pine_client import PineClient
from backend.app.store import SessionStore


@dataclass(frozen=True)
class ResolvedRankingDependencies:
    card_info: CardInfo
    fetch_result: FetchResult
    historical_rates: list[HistoricalRate]


class RankingDependencyOrchestrator:
    def __init__(
        self,
        *,
        bin_lookup: BinLookup,
        pine_client: PineClient,
        session_store: SessionStore,
        timeout_budget_ms: int = 150,
    ) -> None:
        self.bin_lookup = bin_lookup
        self.pine_client = pine_client
        self.session_store = session_store
        self.timeout_budget_ms = timeout_budget_ms

    def resolve(
        self,
        *,
        bin_number: str,
        merchant_category: str,
        offer_request: OfferDiscoveryRequest,
    ) -> ResolvedRankingDependencies:
        deadline = time.perf_counter() + (self.timeout_budget_ms / 1000)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=3)
        futures = {
            "card_info": executor.submit(self.bin_lookup.resolve, bin_number),
            "fetch_result": executor.submit(self.pine_client.fetch_offers, offer_request),
            "historical_rates": executor.submit(
                self.session_store.get_historical_rates, bin_number[:4], merchant_category
            ),
        }

        try:
            card_info = self._resolve_future(
                futures["card_info"],
                deadline=deadline,
                default_value=UNKNOWN_CARD,
            )
            fetch_result = self._resolve_future(
                futures["fetch_result"],
                deadline=deadline,
                default_value=self._build_fallback_fetch_result(
                    reason="shared_timeout",
                    offer_request=offer_request,
                ),
                fallback_reason="shared_timeout",
                offer_request=offer_request,
            )
            historical_rates = self._resolve_future(
                futures["historical_rates"],
                deadline=deadline,
                default_value=[],
            )
            return ResolvedRankingDependencies(
                card_info=card_info,
                fetch_result=fetch_result,
                historical_rates=historical_rates,
            )
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def _resolve_future(
        self,
        future,
        *,
        deadline: float,
        default_value,
        fallback_reason: str | None = None,
        offer_request: OfferDiscoveryRequest | None = None,
    ):
        remaining = max(0.0, deadline - time.perf_counter())
        try:
            return future.result(timeout=remaining)
        except concurrent.futures.TimeoutError:
            return (
                self._build_fallback_fetch_result(reason=fallback_reason, offer_request=offer_request)
                if fallback_reason
                else default_value
            )
        except Exception:
            return (
                self._build_fallback_fetch_result(reason="dependency_error", offer_request=offer_request)
                if fallback_reason
                else default_value
            )

    def _build_fallback_fetch_result(
        self,
        *,
        reason: str,
        offer_request: OfferDiscoveryRequest | None = None,
    ) -> FetchResult:
        fallback_method = getattr(self.pine_client, "fallback_fetch_offers", None)
        if callable(fallback_method):
            return fallback_method(reason=reason, offer_request=offer_request)
        return FetchResult(offers=[], source="fixture", fallback=True, reason=reason)

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.app.bin_lookup import BinLookup
from backend.app.models import (
    CardPaymentDetails,
    CheckoutOrderStatus,
    CheckoutSelection,
    CreateOrderRequest,
    CreatePaymentRequest,
    HistoricalRate,
    OfferDiscoveryProduct,
    OfferDiscoveryRequest,
    OfferValidationRequest,
    RankingContext,
    WebhookEventRecord,
)
from backend.app.orchestration import RankingDependencyOrchestrator
from backend.app.pine_client import PineClient, create_pine_client
from backend.app.scoring import build_emi_option_catalog, rank_offers_with_metadata
from backend.app.store import SessionStore
from backend.app.webhooks import verify_signature


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_historical_rates(path: Path) -> list[HistoricalRate]:
    payload = json.loads(path.read_text())
    return [
        HistoricalRate(
            bin_prefix=row["bin_prefix"],
            bank_name=row["bank_name"],
            merchant_category=row["merchant_category"],
            tenure_in_month=row["tenure_in_month"],
            conversion_rate=row["conversion_rate"],
        )
        for row in payload
    ]


def _load_dotenv(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        env[key.strip()] = value.strip()
    return env


class ProductDetail(BaseModel):
    product_code: str
    product_amount: int = Field(..., ge=0)


class SelectedOfferRequest(BaseModel):
    offer_id: str
    scheme_id: str
    issuer_name: str
    tenure_in_month: int = Field(..., ge=0)
    offer_type: str
    program_type: str


class CustomerRequest(BaseModel):
    email: str
    phone: str
    first_name: str
    last_name: str | None = None


class CardPaymentRequest(BaseModel):
    card_number: str = Field(..., min_length=12)
    expiry_month: str = Field(..., min_length=2, max_length=2)
    expiry_year: str = Field(..., min_length=2, max_length=4)
    cvv: str = Field(..., min_length=3, max_length=4)
    card_holder_name: str


class RankOffersRequest(BaseModel):
    bin: str = Field(..., min_length=6)
    cart_total_paisa: int = Field(..., gt=0)
    merchant_id: str
    merchant_category: str = "OTHER"
    product_details: list[ProductDetail] = Field(default_factory=list)
    device_type: str = "DESKTOP"
    session_id: str
    hour_of_day: int | None = Field(default=None, ge=0, le=23)


class LogOutcomeRequest(BaseModel):
    session_id: str
    offer_selected_rank: int | None = None
    offer_selected_issuer: str | None = None
    offer_selected_tenure: int | None = None
    payment_method_used: str


class ValidateOfferRequest(BaseModel):
    session_id: str
    merchant_id: str
    merchant_category: str = "OTHER"
    cart_total_paisa: int = Field(..., gt=0)
    card_number: str = Field(..., min_length=12)
    product_details: list[ProductDetail] = Field(default_factory=list)
    selected_offer: SelectedOfferRequest


class CreateOrderApiRequest(BaseModel):
    session_id: str
    merchant_id: str
    merchant_category: str = "OTHER"
    cart_total_paisa: int = Field(..., gt=0)
    merchant_order_reference: str | None = None
    redirect_url: str | None = None
    customer: CustomerRequest
    product_details: list[ProductDetail] = Field(default_factory=list)
    selected_offer: SelectedOfferRequest


class CreatePaymentApiRequest(BaseModel):
    session_id: str
    merchant_id: str
    order_id: str
    redirect_url: str | None = None
    customer: CustomerRequest
    payment_details: CardPaymentRequest
    selected_offer: SelectedOfferRequest


class ConfigStatus(BaseModel):
    pine_mode: str
    pine_env: str
    has_client_id: bool
    has_client_secret: bool
    has_merchant_id: bool
    has_webhook_secret: bool


def create_app(
    *,
    store: SessionStore | None = None,
    bin_lookup: BinLookup | None = None,
    pine_client: PineClient | None = None,
    timeout_budget_ms: int = 150,
    env_values: dict[str, str] | None = None,
) -> FastAPI:
    root = _repo_root()
    fixture_root = root / "backend" / "tests" / "fixtures"
    env = env_values or _load_dotenv(root / ".env")

    store = store or SessionStore(root / "demo.sqlite3")
    if not store.get_historical_rates("4012", "ELECTRONICS"):
        store.seed_historical_rates(_load_historical_rates(fixture_root / "scoring" / "historical_rates.json"))
    bin_lookup = bin_lookup or BinLookup(fixture_root / "bin" / "demo_bins.json")
    pine_client = pine_client or create_pine_client(env_values=env, fixture_dir=fixture_root / "pine")
    effective_timeout_ms = timeout_budget_ms if timeout_budget_ms != 150 else int(env.get("PINE_TIMEOUT_MS", 150) or 150)

    app = FastAPI(title="Dynamic Affordability Engine Demo")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.store = store
    app.state.bin_lookup = bin_lookup
    app.state.pine_client = pine_client
    app.state.dependency_orchestrator = RankingDependencyOrchestrator(
        bin_lookup=bin_lookup,
        pine_client=pine_client,
        session_store=store,
        timeout_budget_ms=effective_timeout_ms,
    )
    app.state.env = env

    def get_store() -> SessionStore:
        return app.state.store

    def to_selection(selected_offer: SelectedOfferRequest) -> CheckoutSelection:
        return CheckoutSelection(
            offer_id=selected_offer.offer_id,
            scheme_id=selected_offer.scheme_id,
            issuer_name=selected_offer.issuer_name,
            tenure_in_month=selected_offer.tenure_in_month,
            offer_type=selected_offer.offer_type,
            program_type=selected_offer.program_type,
        )

    def products_to_models(product_details: list[ProductDetail]) -> list[OfferDiscoveryProduct]:
        return [
            OfferDiscoveryProduct(
                product_code=detail.product_code,
                product_amount=detail.product_amount,
            )
            for detail in product_details
        ]

    def selection_from_order(order_status: CheckoutOrderStatus) -> CheckoutSelection:
        return CheckoutSelection(
            offer_id=order_status.selected_offer_id,
            scheme_id=order_status.selected_offer_id,
            issuer_name=order_status.selected_offer_issuer,
            tenure_in_month=order_status.selected_offer_tenure,
            offer_type="STANDARD",
            program_type="EMI",
        )

    def webhook_event_type(payload: dict) -> str:
        return str(payload.get("event") or payload.get("event_type") or payload.get("type") or "unknown")

    def webhook_order_id(payload: dict) -> str | None:
        data = payload.get("data", {}) if isinstance(payload.get("data", {}), Mapping) else {}
        order_id = payload.get("order_id") or data.get("order_id")
        return str(order_id) if order_id else None

    def webhook_status(payload: dict) -> str | None:
        data = payload.get("data", {}) if isinstance(payload.get("data", {}), Mapping) else {}
        status = payload.get("status") or payload.get("order_status") or data.get("status") or data.get("order_status")
        return str(status) if status else None

    @app.get("/api/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/api/config/status")
    @app.get("/v1/config/status")
    def config_status() -> ConfigStatus:
        env_values = app.state.env
        return ConfigStatus(
            pine_mode=app.state.pine_client.mode,
            pine_env=env_values.get("PINE_ENV", "fixture"),
            has_client_id=bool(env_values.get("PINE_CLIENT_ID")),
            has_client_secret=bool(env_values.get("PINE_CLIENT_SECRET")),
            has_merchant_id=bool(env_values.get("PINE_MERCHANT_ID")),
            has_webhook_secret=bool(env_values.get("PINE_WEBHOOK_SECRET")),
        )

    @app.post("/api/rank-offers")
    @app.post("/v1/rank-offers")
    def rank_offers_endpoint(
        request: RankOffersRequest,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        started_at = time.perf_counter()
        offer_request = OfferDiscoveryRequest(
            bin_number=request.bin,
            cart_total_paisa=request.cart_total_paisa,
            merchant_id=request.merchant_id,
            session_id=request.session_id,
            product_details=[
                OfferDiscoveryProduct(
                    product_code=detail.product_code,
                    product_amount=detail.product_amount,
                )
                for detail in request.product_details
            ],
        )
        resolved_dependencies = app.state.dependency_orchestrator.resolve(
            bin_number=request.bin,
            merchant_category=request.merchant_category,
            offer_request=offer_request,
        )
        card_info = resolved_dependencies.card_info
        fetch_result = resolved_dependencies.fetch_result
        historical_rates = resolved_dependencies.historical_rates
        context = RankingContext(
            bin_number=request.bin,
            card_info=card_info,
            cart_total_paisa=request.cart_total_paisa,
            merchant_id=request.merchant_id,
            merchant_category=request.merchant_category,
            device_type=request.device_type,
            available_offers=fetch_result.offers,
            historical_rates=historical_rates,
            session_id=request.session_id,
            hour_of_day=request.hour_of_day if request.hour_of_day is not None else datetime.now().hour,
        )
        ranking_result = rank_offers_with_metadata(context, llm_enabled=True)
        top_recommendations = ranking_result.offers[:3]
        all_emi_options = build_emi_option_catalog(context, ranking_result.offers)
        llm_reasoning = ranking_result.llm_reasoning
        if llm_reasoning is None and fetch_result.fallback and fetch_result.reason:
            llm_reasoning = f"Fallback triggered: {fetch_result.reason}"
        payload = {
            "session_id": request.session_id,
            "ranked_offers": [offer.to_dict() for offer in ranking_result.offers],
            "top_recommendations": [offer.to_dict() for offer in top_recommendations],
            "all_emi_options": all_emi_options,
            "card_context": card_info.to_dict(),
            "fallback": fetch_result.fallback,
            "fallback_reason": fetch_result.reason,
            "latency_ms": int((time.perf_counter() - started_at) * 1000),
            "source": fetch_result.source,
            "hour_of_day": context.hour_of_day,
            "llm_invoked": ranking_result.llm_invoked,
            "llm_reasoning": llm_reasoning,
        }
        session_store.create_session(
            {
                "session_id": request.session_id,
                "merchant_id": request.merchant_id,
                "merchant_category": request.merchant_category,
                "bin_prefix": request.bin[:6],
                "bank_name": card_info.bank_name,
                "card_type": card_info.card_type,
                "card_tier": card_info.card_tier,
                "cart_total_paisa": request.cart_total_paisa,
                "device_type": request.device_type,
                "hour_of_day": context.hour_of_day,
                "ranked_offers": payload["ranked_offers"],
                "fallback_mode": payload["fallback"],
                "llm_invoked": ranking_result.llm_invoked,
                "llm_reasoning": llm_reasoning,
            }
        )
        return payload

    @app.post("/api/log-outcome")
    @app.post("/v1/log-outcome")
    def log_outcome_endpoint(
        request: LogOutcomeRequest,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        try:
            session_store.log_outcome(request.model_dump())
        except Exception:
            return {"ok": True}
        return {"ok": True}

    @app.post("/api/checkout/validate-offer")
    @app.post("/v1/checkout/validate-offer")
    def validate_offer_endpoint(request: ValidateOfferRequest) -> dict:
        result = app.state.pine_client.validate_offer(
            OfferValidationRequest(
                session_id=request.session_id,
                merchant_id=request.merchant_id,
                merchant_category=request.merchant_category,
                cart_total_paisa=request.cart_total_paisa,
                card_number=request.card_number,
                selected_offer=to_selection(request.selected_offer),
                product_details=products_to_models(request.product_details),
            )
        )
        return result.to_dict()

    @app.post("/api/checkout/create-order")
    @app.post("/v1/checkout/create-order")
    def create_order_endpoint(
        request: CreateOrderApiRequest,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        merchant_order_reference = request.merchant_order_reference or f"{request.session_id}-order"
        order_status = app.state.pine_client.create_order(
            CreateOrderRequest(
                session_id=request.session_id,
                merchant_id=request.merchant_id,
                merchant_category=request.merchant_category,
                cart_total_paisa=request.cart_total_paisa,
                merchant_order_reference=merchant_order_reference,
                customer_email=request.customer.email,
                customer_phone=request.customer.phone,
                customer_first_name=request.customer.first_name,
                customer_last_name=request.customer.last_name,
                redirect_url=request.redirect_url,
                selected_offer=to_selection(request.selected_offer),
                product_details=products_to_models(request.product_details),
            )
        )
        session_store.upsert_checkout_order(order_status)
        return order_status.to_dict()

    @app.post("/api/checkout/create-payment")
    @app.post("/v1/checkout/create-payment")
    def create_payment_endpoint(
        request: CreatePaymentApiRequest,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        stored_order = session_store.get_checkout_order(request.order_id)
        order_status = app.state.pine_client.create_payment(
            CreatePaymentRequest(
                session_id=request.session_id,
                merchant_id=request.merchant_id,
                order_id=request.order_id,
                redirect_url=request.redirect_url,
                customer_email=request.customer.email,
                customer_phone=request.customer.phone,
                selected_offer=to_selection(request.selected_offer),
                payment_details=CardPaymentDetails(
                    card_number=request.payment_details.card_number,
                    expiry_month=request.payment_details.expiry_month,
                    expiry_year=request.payment_details.expiry_year,
                    cvv=request.payment_details.cvv,
                    card_holder_name=request.payment_details.card_holder_name,
                ),
            )
        )
        if stored_order is not None and (
            not order_status.merchant_order_reference
            or order_status.merchant_order_reference.startswith("fixture-ref-")
        ):
            order_status = CheckoutOrderStatus(
                order_id=order_status.order_id,
                session_id=order_status.session_id,
                merchant_order_reference=stored_order.merchant_order_reference,
                status=order_status.status,
                source=order_status.source,
                fallback=order_status.fallback,
                reason=order_status.reason,
                selected_offer_id=order_status.selected_offer_id,
                selected_offer_issuer=order_status.selected_offer_issuer,
                selected_offer_tenure=order_status.selected_offer_tenure,
                payment_id=order_status.payment_id,
                payment_status=order_status.payment_status,
                challenge_url=order_status.challenge_url,
                redirect_url=order_status.redirect_url,
                raw=order_status.raw,
            )
        session_store.upsert_checkout_order(order_status)
        return order_status.to_dict()

    @app.get("/api/checkout/orders/{order_id}")
    @app.get("/v1/checkout/orders/{order_id}")
    def get_checkout_order(
        order_id: str,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        stored_order = session_store.get_checkout_order(order_id)
        if stored_order is None:
            raise HTTPException(status_code=404, detail="order_not_found")
        refreshed_order = app.state.pine_client.get_order(
            order_id,
            session_id=stored_order.session_id,
            merchant_order_reference=stored_order.merchant_order_reference,
            selected_offer=selection_from_order(stored_order),
        )
        session_store.upsert_checkout_order(refreshed_order)
        return refreshed_order.to_dict()

    @app.post("/api/webhooks/pine")
    async def pine_webhook(
        request: Request,
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        raw_body = await request.body()
        try:
            payload = json.loads(raw_body.decode() or "{}")
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="invalid_json") from exc

        env_values = app.state.env
        secret = env_values.get("PINE_WEBHOOK_SECRET", "")
        header_name = env_values.get("PINE_WEBHOOK_SIGNATURE_HEADER", "x-verify")
        signature_valid = bool(secret) and verify_signature(
            payload=raw_body,
            headers=request.headers,
            secret=secret,
            header_name=header_name,
        )
        order_id = webhook_order_id(payload)
        status = webhook_status(payload)
        event_record = WebhookEventRecord(
            order_id=order_id,
            event_type=webhook_event_type(payload),
            status=status,
            signature_valid=signature_valid,
            source="webhook",
            payload=payload,
            headers=dict(request.headers),
        )
        session_store.log_webhook_event(event_record)
        if not signature_valid:
            raise HTTPException(status_code=400, detail="invalid_signature")

        stored_order = session_store.get_checkout_order(order_id) if order_id else None
        if stored_order is not None:
            session_store.upsert_checkout_order(
                CheckoutOrderStatus(
                    order_id=stored_order.order_id,
                    session_id=stored_order.session_id,
                    merchant_order_reference=stored_order.merchant_order_reference,
                    status=status or stored_order.status,
                    source="webhook",
                    fallback=False,
                    reason=None,
                    selected_offer_id=stored_order.selected_offer_id,
                    selected_offer_issuer=stored_order.selected_offer_issuer,
                    selected_offer_tenure=stored_order.selected_offer_tenure,
                    payment_id=stored_order.payment_id,
                    payment_status=status or stored_order.payment_status,
                    challenge_url=stored_order.challenge_url,
                    redirect_url=stored_order.redirect_url,
                    raw=payload,
                )
            )
        return {
            "ok": True,
            "verified": True,
            "order_id": order_id,
            "event_type": event_record.event_type,
            "status": status,
        }

    @app.get("/api/analytics/summary")
    @app.get("/v1/analytics/summary")
    def analytics_summary(
        session_store: SessionStore = Depends(get_store),
    ) -> dict:
        return session_store.get_analytics_summary()

    return app

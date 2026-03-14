from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import httpx

from backend.app.models import (
    CardPaymentDetails,
    CheckoutOrderStatus,
    CheckoutSelection,
    CreateOrderRequest,
    CreatePaymentRequest,
    FetchResult,
    Offer,
    OfferDiscoveryRequest,
    OfferValidationRequest,
    OfferValidationResult,
)


SUBVENTION_TYPES = {
    1: "NO_COST",
    2: "LOW_COST",
    3: "STANDARD",
}

LIVE_BASE_URLS = {
    "uat": "https://pluraluat.v2.pinepg.in",
    "prod": "https://api.pluralpay.in",
    "production": "https://api.pluralpay.in",
}


class PineClient(Protocol):
    mode: str

    def fetch_offers(self, offer_request: OfferDiscoveryRequest) -> FetchResult: ...

    def validate_offer(self, validation_request: OfferValidationRequest) -> OfferValidationResult: ...

    def create_order(self, order_request: CreateOrderRequest) -> CheckoutOrderStatus: ...

    def create_payment(self, payment_request: CreatePaymentRequest) -> CheckoutOrderStatus: ...

    def get_order(
        self,
        order_id: str,
        *,
        session_id: str = "",
        merchant_order_reference: str = "",
        selected_offer: CheckoutSelection | None = None,
    ) -> CheckoutOrderStatus: ...

    def fallback_fetch_offers(
        self,
        *,
        reason: str,
        offer_request: OfferDiscoveryRequest | None = None,
    ) -> FetchResult: ...


@dataclass(frozen=True)
class LivePineConfig:
    env: str
    client_id: str
    client_secret: str
    merchant_id: str
    auth_url: str
    offer_discovery_url: str
    offer_validation_url: str
    order_url: str
    payment_url: str
    order_status_url_template: str
    timeout_seconds: float

    @classmethod
    def from_env(cls, env_values: dict[str, str]) -> LivePineConfig | None:
        env_name = env_values.get("PINE_ENV", "fixture").strip().lower()
        client_id = env_values.get("PINE_CLIENT_ID", "").strip()
        client_secret = env_values.get("PINE_CLIENT_SECRET", "").strip()
        merchant_id = env_values.get("PINE_MERCHANT_ID", "").strip()
        base_url = env_values.get("PINE_BASE_URL", "").strip() or LIVE_BASE_URLS.get(env_name)
        if not base_url or not client_id or not client_secret or not merchant_id:
            return None
        auth_url = env_values.get("PINE_AUTH_URL", "").strip() or f"{base_url}/api/auth/v1/token"
        offer_discovery_url = (
            env_values.get("PINE_DISCOVERY_URL", "").strip()
            or f"{base_url}/api/affordability/v1/offer/discovery"
        )
        offer_validation_url = (
            env_values.get("PINE_OFFER_VALIDATION_URL", "").strip()
            or f"{base_url}/api/affordability/v1/offer/validation"
        )
        order_url = env_values.get("PINE_ORDER_URL", "").strip() or f"{base_url}/api/orders/v1/order"
        payment_url = env_values.get("PINE_PAYMENT_URL", "").strip() or f"{base_url}/api/payments/v1/payment"
        order_status_url_template = (
            env_values.get("PINE_ORDER_STATUS_URL", "").strip()
            or f"{base_url}/api/orders/v1/order/{{order_id}}"
        )
        timeout_ms = int(env_values.get("PINE_TIMEOUT_MS", "1200") or "1200")
        return cls(
            env=env_name,
            client_id=client_id,
            client_secret=client_secret,
            merchant_id=merchant_id,
            auth_url=auth_url,
            offer_discovery_url=offer_discovery_url,
            offer_validation_url=offer_validation_url,
            order_url=order_url,
            payment_url=payment_url,
            order_status_url_template=order_status_url_template,
            timeout_seconds=max(timeout_ms, 100) / 1000,
        )


class FixturePineClient:
    def __init__(self, fixture_dir: Path, mode: str = "fixture") -> None:
        self.fixture_dir = Path(fixture_dir)
        self.mode = mode

    def fetch_offers(self, offer_request: OfferDiscoveryRequest) -> FetchResult:
        fixture_name = self._select_fixture(offer_request.bin_number)
        if fixture_name == "timeout_case.json":
            offers = self._load_offers("hdfc_success.json")
            return FetchResult(offers=offers, source="fixture", fallback=True, reason="timeout")

        offers = self._load_offers(fixture_name)
        return FetchResult(offers=offers, source=self.mode, fallback=False, reason=None)

    def fallback_fetch_offers(
        self,
        *,
        reason: str,
        offer_request: OfferDiscoveryRequest | None = None,
    ) -> FetchResult:
        fixture_name = "hdfc_success.json"
        if offer_request is not None:
            fixture_name = self._select_fixture(offer_request.bin_number)
        if fixture_name == "timeout_case.json":
            fixture_name = "hdfc_success.json"
        offers = self._load_offers(fixture_name)
        return FetchResult(offers=offers, source="fixture", fallback=True, reason=reason)

    def validate_offer(self, validation_request: OfferValidationRequest) -> OfferValidationResult:
        eligible = bool(validation_request.selected_offer.offer_id and validation_request.card_number)
        return OfferValidationResult(
            eligible=eligible,
            source=self.mode,
            fallback=False,
            reason=None,
            message=(
                "Fixture validation approved the selected EMI offer."
                if eligible
                else "Fixture validation could not approve the selected EMI offer."
            ),
            raw={
                "validation": "fixture",
                "selected_offer": validation_request.selected_offer.to_dict(),
                "merchant_id": validation_request.merchant_id,
            },
        )

    def create_order(self, order_request: CreateOrderRequest) -> CheckoutOrderStatus:
        order_id = f"fixture-order-{order_request.session_id}"
        return CheckoutOrderStatus(
            order_id=order_id,
            session_id=order_request.session_id,
            merchant_order_reference=order_request.merchant_order_reference,
            status="CREATED",
            source=self.mode,
            fallback=False,
            reason=None,
            selected_offer_id=order_request.selected_offer.offer_id,
            selected_offer_issuer=order_request.selected_offer.issuer_name,
            selected_offer_tenure=order_request.selected_offer.tenure_in_month,
            redirect_url=order_request.redirect_url,
            raw={
                "order_id": order_id,
                "merchant_order_reference": order_request.merchant_order_reference,
                "status": "CREATED",
            },
        )

    def create_payment(self, payment_request: CreatePaymentRequest) -> CheckoutOrderStatus:
        challenge_url = f"https://demo.pinelabs.local/challenge/{payment_request.order_id}"
        return CheckoutOrderStatus(
            order_id=payment_request.order_id,
            session_id=payment_request.session_id,
            merchant_order_reference=f"fixture-ref-{payment_request.session_id}",
            status="PENDING_PAYMENT",
            source=self.mode,
            fallback=False,
            reason=None,
            selected_offer_id=payment_request.selected_offer.offer_id,
            selected_offer_issuer=payment_request.selected_offer.issuer_name,
            selected_offer_tenure=payment_request.selected_offer.tenure_in_month,
            payment_id=f"fixture-payment-{payment_request.session_id}",
            payment_status="REQUIRES_ACTION",
            challenge_url=challenge_url,
            redirect_url=payment_request.redirect_url,
            raw={
                "payment_id": f"fixture-payment-{payment_request.session_id}",
                "payment_status": "REQUIRES_ACTION",
                "payment_method": {
                    "card": {
                        "tokenized_data": {
                            "challenge_url": challenge_url,
                        }
                    }
                },
            },
        )

    def get_order(
        self,
        order_id: str,
        *,
        session_id: str = "",
        merchant_order_reference: str = "",
        selected_offer: CheckoutSelection | None = None,
    ) -> CheckoutOrderStatus:
        fallback_offer = selected_offer or CheckoutSelection(
            offer_id="fixture-offer",
            scheme_id="fixture-scheme",
            issuer_name="UNKNOWN",
            tenure_in_month=0,
            offer_type="STANDARD",
            program_type="EMI",
        )
        return CheckoutOrderStatus(
            order_id=order_id,
            session_id=session_id,
            merchant_order_reference=merchant_order_reference or f"fixture-ref-{session_id or 'demo'}",
            status="PENDING_PAYMENT",
            source=self.mode,
            fallback=False,
            reason=None,
            selected_offer_id=fallback_offer.offer_id,
            selected_offer_issuer=fallback_offer.issuer_name,
            selected_offer_tenure=fallback_offer.tenure_in_month,
            payment_id=f"fixture-payment-{session_id or 'demo'}",
            payment_status="REQUIRES_ACTION",
            challenge_url=f"https://demo.pinelabs.local/challenge/{order_id}",
            raw={
                "order_id": order_id,
                "status": "PENDING_PAYMENT",
            },
        )

    def _select_fixture(self, bin_number: str) -> str:
        prefix = bin_number[:6]
        if prefix in {"401200", "400000", "524181"}:
            return "hdfc_success.json"
        if prefix in {"512345", "437551"}:
            return "icici_success.json"
        if prefix == "411111":
            return "axis_success.json"
        if prefix == "000000":
            return "timeout_case.json"
        if prefix == "888888":
            return "empty_offers.json"
        return "hdfc_success.json"

    def _load_offers(self, fixture_name: str) -> list[Offer]:
        payload = json.loads((self.fixture_dir / fixture_name).read_text())
        return normalize_offers(payload)


class LivePineClient:
    mode = "live"

    def __init__(
        self,
        *,
        config: LivePineConfig,
        fallback_client: FixturePineClient,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.config = config
        self.fallback_client = fallback_client
        self.http_client = http_client or httpx.Client(timeout=config.timeout_seconds)
        self._token_lock = threading.Lock()
        self._access_token: str | None = None
        self._token_expires_at = 0.0

    def fetch_offers(self, offer_request: OfferDiscoveryRequest) -> FetchResult:
        try:
            payload = self._fetch_live_payload(offer_request)
            offers = normalize_offers(payload)
            return FetchResult(offers=offers, source=self.mode, fallback=False, reason=None)
        except Exception as exc:
            return self.fallback_fetch_offers(
                reason=self._classify_error(exc),
                offer_request=offer_request,
            )

    def validate_offer(self, validation_request: OfferValidationRequest) -> OfferValidationResult:
        try:
            payload = self._post_with_auth(
                self.config.offer_validation_url,
                self._build_offer_validation_payload(validation_request),
            )
            return OfferValidationResult(
                eligible=_extract_validation_eligibility(payload),
                source=self.mode,
                fallback=False,
                reason=None,
                message=_extract_validation_message(payload),
                raw=payload,
            )
        except Exception as exc:
            result = self.fallback_client.validate_offer(validation_request)
            return OfferValidationResult(
                eligible=result.eligible,
                source="fixture",
                fallback=True,
                reason=self._classify_error(exc),
                message=result.message,
                raw=result.raw,
            )

    def create_order(self, order_request: CreateOrderRequest) -> CheckoutOrderStatus:
        try:
            payload = self._post_with_auth(
                self.config.order_url,
                self._build_create_order_payload(order_request),
            )
            return _checkout_order_status_from_payload(
                payload,
                session_id=order_request.session_id,
                merchant_order_reference=order_request.merchant_order_reference,
                selected_offer=order_request.selected_offer,
                source=self.mode,
                fallback=False,
                reason=None,
            )
        except Exception as exc:
            result = self.fallback_client.create_order(order_request)
            return CheckoutOrderStatus(
                **{
                    **result.to_dict(),
                    "source": "fixture",
                    "fallback": True,
                    "reason": self._classify_error(exc),
                }
            )

    def create_payment(self, payment_request: CreatePaymentRequest) -> CheckoutOrderStatus:
        try:
            payload = self._post_with_auth(
                self.config.payment_url,
                self._build_create_payment_payload(payment_request),
            )
            return _checkout_order_status_from_payload(
                payload,
                session_id=payment_request.session_id,
                merchant_order_reference=payload.get("merchant_order_reference", ""),
                selected_offer=payment_request.selected_offer,
                source=self.mode,
                fallback=False,
                reason=None,
            )
        except Exception as exc:
            result = self.fallback_client.create_payment(payment_request)
            return CheckoutOrderStatus(
                **{
                    **result.to_dict(),
                    "source": "fixture",
                    "fallback": True,
                    "reason": self._classify_error(exc),
                }
            )

    def get_order(
        self,
        order_id: str,
        *,
        session_id: str = "",
        merchant_order_reference: str = "",
        selected_offer: CheckoutSelection | None = None,
    ) -> CheckoutOrderStatus:
        fallback_selection = selected_offer or CheckoutSelection(
            offer_id="unknown-offer",
            scheme_id="unknown-scheme",
            issuer_name="UNKNOWN",
            tenure_in_month=0,
            offer_type="STANDARD",
            program_type="EMI",
        )
        try:
            payload = self._get_with_auth(self.config.order_status_url_template.format(order_id=order_id))
            return _checkout_order_status_from_payload(
                payload,
                session_id=session_id,
                merchant_order_reference=merchant_order_reference,
                selected_offer=fallback_selection,
                source=self.mode,
                fallback=False,
                reason=None,
                fallback_order_id=order_id,
            )
        except Exception as exc:
            result = self.fallback_client.get_order(
                order_id,
                session_id=session_id,
                merchant_order_reference=merchant_order_reference,
                selected_offer=fallback_selection,
            )
            return CheckoutOrderStatus(
                **{
                    **result.to_dict(),
                    "source": "fixture",
                    "fallback": True,
                    "reason": self._classify_error(exc),
                }
            )

    def fallback_fetch_offers(
        self,
        *,
        reason: str,
        offer_request: OfferDiscoveryRequest | None = None,
    ) -> FetchResult:
        return self.fallback_client.fallback_fetch_offers(reason=reason, offer_request=offer_request)

    def _fetch_live_payload(self, offer_request: OfferDiscoveryRequest) -> dict:
        return self._post_with_auth(
            self.config.offer_discovery_url,
            self._build_offer_discovery_payload(offer_request),
        )

    def _get_access_token(self, *, force_refresh: bool = False) -> str:
        with self._token_lock:
            if not force_refresh and self._access_token and time.time() < self._token_expires_at:
                return self._access_token

            response = self.http_client.post(
                self.config.auth_url,
                headers=self._request_headers(),
                json={
                    "client_id": self.config.client_id,
                    "client_secret": self.config.client_secret,
                    "grant_type": "client_credentials",
                },
            )
            response.raise_for_status()
            payload = response.json()
            token = (
                payload.get("access_token")
                or payload.get("token")
                or payload.get("data", {}).get("access_token")
            )
            if not token:
                raise ValueError("missing_access_token")
            expires_in = int(
                payload.get("expires_in")
                or payload.get("data", {}).get("expires_in")
                or 900
            )
            self._access_token = token
            self._token_expires_at = time.time() + max(expires_in - 30, 30)
            return token

    def _request_headers(self, access_token: str | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Request-ID": str(uuid.uuid4()),
            "Request-Timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    def _post_with_auth(self, url: str, payload: dict) -> dict:
        token = self._get_access_token()
        response = self.http_client.post(
            url,
            headers=self._request_headers(token),
            json=payload,
        )
        if response.status_code == 401:
            token = self._get_access_token(force_refresh=True)
            response = self.http_client.post(
                url,
                headers=self._request_headers(token),
                json=payload,
            )
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ValueError("unexpected_live_payload")
        return body

    def _get_with_auth(self, url: str) -> dict:
        token = self._get_access_token()
        response = self.http_client.get(url, headers=self._request_headers(token))
        if response.status_code == 401:
            token = self._get_access_token(force_refresh=True)
            response = self.http_client.get(url, headers=self._request_headers(token))
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ValueError("unexpected_live_payload")
        return body

    # Maps 6-digit BIN prefix → full 16-digit UAT test card number
    _TEST_CARD_MAP: dict[str, str] = {
        "400000": "4000000040001000",  # HDFC CC VISA
        "524181": "5241810000000000",  # HDFC CC Mastercard
        "376930": "3769300037693999",  # ICICI CC Amex
        "437551": "4375512000000003",  # ICICI CC VISA
        "469000": "4690000046910000",  # HDFC DC VISA
        "416021": "4160210041602199",  # HDFC DC VISA (2)
        "601000": "6010000060200000",  # ICICI DC RuPay
        "401200": "4012001037141112",  # VISA Indian Payments
        "520000": "5200000000001096",  # Mastercard Indian Payments
    }

    def _build_offer_discovery_payload(self, offer_request: OfferDiscoveryRequest) -> dict:
        bin_prefix = offer_request.bin_number[:6]
        test_card_number = self._TEST_CARD_MAP.get(bin_prefix)
        payload: dict = {
            "order_amount": {
                "currency": "INR",
                "value": offer_request.cart_total_paisa,
            },
            "issuer": {
                "bin": offer_request.bin_number.ljust(8, "0")[:8],
            },
            "customer_details": {
                "customer_id": offer_request.session_id,
            },
        }
        if offer_request.product_details:
            payload["product_details"] = [product.to_pine_dict() for product in offer_request.product_details]
        return payload

    def _build_offer_validation_payload(self, validation_request: OfferValidationRequest) -> dict:
        return {
            "merchant_id": validation_request.merchant_id,
            "order_amount": {
                "currency": "INR",
                "value": validation_request.cart_total_paisa,
            },
            "payment_method": {
                "type": "CARD",
                "card": {
                    "tokenized": False,
                    "card_number": validation_request.card_number,
                },
            },
            "offer_data": [_offer_data(validation_request.selected_offer)],
            "product_details": [product.to_pine_dict() for product in validation_request.product_details],
            "metadata": {
                "session_id": validation_request.session_id,
                "merchant_category": validation_request.merchant_category,
            },
        }

    def _build_create_order_payload(self, order_request: CreateOrderRequest) -> dict:
        customer = {
            "email_id": order_request.customer_email,
            "mobile_number": order_request.customer_phone,
            "first_name": order_request.customer_first_name,
        }
        if order_request.customer_last_name:
            customer["last_name"] = order_request.customer_last_name
        payload = {
            "merchant_order_reference": order_request.merchant_order_reference,
            "order_amount": {
                "currency": "INR",
                "value": order_request.cart_total_paisa,
            },
            "pre_auth": False,
            "purchase_details": {
                "customer": customer,
            },
            "notes": {
                "session_id": order_request.session_id,
                "selected_offer_id": order_request.selected_offer.offer_id,
                "merchant_category": order_request.merchant_category,
            },
            "product_details": [product.to_pine_dict() for product in order_request.product_details],
        }
        if order_request.redirect_url:
            payload["redirect_url"] = order_request.redirect_url
        return payload

    def _build_create_payment_payload(self, payment_request: CreatePaymentRequest) -> dict:
        payment_details: CardPaymentDetails = payment_request.payment_details
        payload = {
            "order_id": payment_request.order_id,
            "payment_method": {
                "type": "CARD",
                "card": {
                    "tokenized": False,
                    "card_number": payment_details.card_number,
                    "name_on_card": payment_details.card_holder_name,
                    "expiry_month": payment_details.expiry_month,
                    "expiry_year": payment_details.expiry_year,
                    "cvv": payment_details.cvv,
                    "save_card": False,
                    "registered_mobile_number": payment_request.customer_phone,
                },
            },
            "offer_data": [_offer_data(payment_request.selected_offer)],
            "metadata": {
                "session_id": payment_request.session_id,
                "email_id": payment_request.customer_email,
            },
        }
        if payment_request.redirect_url:
            payload["redirect_url"] = payment_request.redirect_url
        return payload

    def _classify_error(self, exc: Exception) -> str:
        if isinstance(exc, httpx.TimeoutException):
            return "live_timeout"
        if isinstance(exc, httpx.ConnectError):
            return "live_connect_error"
        if isinstance(exc, httpx.RequestError):
            return "live_request_error"
        if isinstance(exc, httpx.HTTPStatusError):
            status_code = exc.response.status_code
            path = exc.request.url.path
            if path.endswith("/token") and status_code in {401, 403}:
                return "auth_failed"
            if status_code in {401, 403}:
                return "discovery_unauthorized"
            return f"http_{status_code}"
        if isinstance(exc, ValueError):
            return str(exc)
        return "live_error"


def _offer_data(selection: CheckoutSelection) -> dict:
    return {
        "offer_id": selection.offer_id,
        "offer_parameter_id": selection.scheme_id,
        "offer_type": selection.program_type,
    }


def _extract_validation_eligibility(payload: dict) -> bool:
    if "eligible" in payload:
        return bool(payload["eligible"])
    if "valid" in payload:
        return bool(payload["valid"])
    status = str(payload.get("status") or payload.get("result") or "").upper()
    return status in {"VALID", "ELIGIBLE", "SUCCESS", "APPROVED"}


def _extract_validation_message(payload: dict) -> str:
    return (
        str(payload.get("message") or payload.get("description") or "").strip()
        or "Pine Labs offer validation completed."
    )


def _extract_order_status(payload: dict) -> str:
    payment = _extract_primary_payment(payload)
    return str(
        payload.get("status")
        or payload.get("order_status")
        or payment.get("status")
        or payment.get("payment_status")
        or "CREATED"
    )


def _extract_primary_payment(payload: dict) -> dict:
    payments = payload.get("payments")
    if isinstance(payments, list) and payments:
        first_payment = payments[0]
        if isinstance(first_payment, dict):
            return first_payment
    if isinstance(payload.get("payment"), dict):
        return payload["payment"]
    return payload


def _extract_challenge_url(payload: dict) -> str | None:
    payment = _extract_primary_payment(payload)
    tokenized_data = (
        payment.get("payment_method", {})
        .get("card", {})
        .get("tokenized_data", {})
    )
    challenge_url = tokenized_data.get("challenge_url") or payload.get("challenge_url")
    return str(challenge_url) if challenge_url else None


def _checkout_order_status_from_payload(
    payload: dict,
    *,
    session_id: str,
    merchant_order_reference: str,
    selected_offer: CheckoutSelection,
    source: str,
    fallback: bool,
    reason: str | None,
    fallback_order_id: str | None = None,
) -> CheckoutOrderStatus:
    payment = _extract_primary_payment(payload)
    order_id = str(payload.get("order_id") or payload.get("id") or payment.get("order_id") or fallback_order_id or "")
    return CheckoutOrderStatus(
        order_id=order_id,
        session_id=session_id,
        merchant_order_reference=str(
            payload.get("merchant_order_reference")
            or merchant_order_reference
            or payment.get("merchant_order_reference")
            or ""
        ),
        status=_extract_order_status(payload),
        source=source,
        fallback=fallback,
        reason=reason,
        selected_offer_id=selected_offer.offer_id,
        selected_offer_issuer=selected_offer.issuer_name,
        selected_offer_tenure=selected_offer.tenure_in_month,
        payment_id=str(payment.get("id") or payment.get("payment_id") or "") or None,
        payment_status=str(payment.get("status") or payment.get("payment_status") or "") or None,
        challenge_url=_extract_challenge_url(payload),
        redirect_url=str(payload.get("redirect_url") or payment.get("redirect_url") or "") or None,
        raw=payload,
    )


def create_pine_client(
    *,
    env_values: dict[str, str],
    fixture_dir: Path,
    http_client: httpx.Client | None = None,
) -> PineClient:
    fixture_client = FixturePineClient(fixture_dir, mode="fixture")
    live_config = LivePineConfig.from_env(env_values)
    if live_config is None:
        return fixture_client
    return LivePineClient(config=live_config, fallback_client=fixture_client, http_client=http_client)


def normalize_offers(payload: dict) -> list[Offer]:
    if "issuer" in payload:
        return _normalize_fixture_offers(payload)
    if "issuers" in payload:
        return _normalize_live_offers(payload)
    return []


def _normalize_fixture_offers(payload: dict) -> list[Offer]:
    offers: list[Offer] = []
    default_rank = 1
    for issuer in payload.get("issuer", []):
        for tenure in issuer.get("list_emi_tenure", []):
            scheme = tenure.get("offer_scheme", {})
            offers.append(
                Offer(
                    offer_id=scheme.get("scheme_id") or tenure.get("tenure_id"),
                    issuer_name=issuer["issuer_name"],
                    tenure_in_month=int(tenure["tenure_in_month"]),
                    monthly_installment=int(tenure["monthly_installment"]),
                    is_debit_emi_issuer=bool(issuer.get("is_debit_emi_issuer", False)),
                    min_amount_paisa=int(tenure.get("min_amount_paisa", 0)),
                    offer_type=SUBVENTION_TYPES.get(int(scheme.get("subvention_type", 3)), "STANDARD"),
                    scheme_id=scheme.get("scheme_id", tenure.get("tenure_id", "UNKNOWN")),
                    program_type=scheme.get("program_type", "EMI"),
                    brand_offer=bool(scheme.get("brand_offer", False)),
                    raw=tenure,
                    default_rank=default_rank,
                )
            )
            default_rank += 1
    return offers


def _normalize_live_offers(payload: dict) -> list[Offer]:
    offers: list[Offer] = []
    default_rank = 1
    for issuer in payload.get("issuers", []):
        issuer_name = issuer.get("name", "UNKNOWN ISSUER")
        issuer_type = str(issuer.get("issuer_type", "")).upper()
        is_debit_emi_issuer = "DEBIT" in issuer_type or issuer_type.startswith("DC_")
        for tenure in issuer.get("tenures", []):
            offer_parameters = tenure.get("issuer_offer_parameters") or []
            primary_offer = offer_parameters[0] if offer_parameters else {}
            monthly_amount = tenure.get("monthly_emi_amount", {}).get("value", 0)
            auth_amount = tenure.get("auth_amount", {}).get("value", 0)
            emi_type = str(tenure.get("emi_type", "STANDARD")).upper()
            offers.append(
                Offer(
                    offer_id=str(primary_offer.get("offer_id") or tenure.get("tenure_id") or default_rank),
                    issuer_name=issuer_name,
                    tenure_in_month=int(tenure.get("tenure_value", 0)),
                    monthly_installment=int(monthly_amount or 0),
                    is_debit_emi_issuer=is_debit_emi_issuer,
                    min_amount_paisa=int(auth_amount or 0),
                    offer_type=_normalize_live_offer_type(emi_type),
                    scheme_id=str(
                        primary_offer.get("offer_parameter_id")
                        or primary_offer.get("offer_id")
                        or tenure.get("tenure_id")
                        or default_rank
                    ),
                    program_type=str(primary_offer.get("program_type", "EMI")),
                    brand_offer=bool(tenure.get("discount") or primary_offer.get("brand_offer")),
                    raw=tenure,
                    default_rank=default_rank,
                )
            )
            default_rank += 1
    return offers


def _normalize_live_offer_type(emi_type: str) -> str:
    if emi_type in {"NO_COST", "NOCOST"}:
        return "NO_COST"
    if emi_type in {"LOW_COST", "LOWCOST"}:
        return "LOW_COST"
    return "STANDARD"

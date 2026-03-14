from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CardInfo:
    bank_name: str
    card_type: str
    card_tier: str
    card_network: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class HistoricalRate:
    bin_prefix: str
    bank_name: str
    merchant_category: str
    tenure_in_month: int
    conversion_rate: float


@dataclass(frozen=True)
class Offer:
    offer_id: str
    issuer_name: str
    tenure_in_month: int
    monthly_installment: int
    is_debit_emi_issuer: bool
    min_amount_paisa: int
    offer_type: str
    scheme_id: str
    program_type: str
    brand_offer: bool
    raw: dict
    default_rank: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ScoreBreakdown:
    bank_match: float
    offer_type: float
    tenure_fit: float
    historical_rate: float
    premium_bonus: float

    @property
    def total(self) -> float:
        return (
            self.bank_match
            + self.offer_type
            + self.tenure_fit
            + self.historical_rate
            + self.premium_bonus
        )

    def to_dict(self) -> dict:
        return {
            "bank_match": self.bank_match,
            "offer_type": self.offer_type,
            "tenure_fit": self.tenure_fit,
            "historical_rate": self.historical_rate,
            "premium_bonus": self.premium_bonus,
            "total": self.total,
        }


@dataclass(frozen=True)
class RankedOffer:
    offer_id: str
    issuer_name: str
    tenure_in_month: int
    monthly_installment: int
    no_cost_emi: bool
    offer_type: str
    score: float
    rank: int
    default_rank: int
    scheme_id: str
    program_type: str
    score_breakdown: dict

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class RankingContext:
    bin_number: str
    card_info: CardInfo
    cart_total_paisa: int
    merchant_id: str
    merchant_category: str
    device_type: str
    available_offers: list[Offer]
    historical_rates: list[HistoricalRate]
    session_id: str
    hour_of_day: int | None = None


@dataclass(frozen=True)
class RankingResult:
    offers: list[RankedOffer]
    llm_invoked: bool
    llm_reasoning: str | None = None


@dataclass(frozen=True)
class FetchResult:
    offers: list[Offer]
    source: str
    fallback: bool
    reason: str | None = None


@dataclass(frozen=True)
class OfferDiscoveryProduct:
    product_code: str
    product_amount: int

    def to_pine_dict(self) -> dict:
        return {
            "product_code": self.product_code,
            "product_amount": {
                "currency": "INR",
                "value": self.product_amount,
            },
        }


@dataclass(frozen=True)
class OfferDiscoveryRequest:
    bin_number: str
    cart_total_paisa: int
    merchant_id: str
    session_id: str
    product_details: list[OfferDiscoveryProduct]


@dataclass(frozen=True)
class CheckoutSelection:
    offer_id: str
    scheme_id: str
    issuer_name: str
    tenure_in_month: int
    offer_type: str
    program_type: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class OfferValidationRequest:
    session_id: str
    merchant_id: str
    merchant_category: str
    cart_total_paisa: int
    card_number: str
    selected_offer: CheckoutSelection
    product_details: list[OfferDiscoveryProduct]


@dataclass(frozen=True)
class CardPaymentDetails:
    card_number: str
    expiry_month: str
    expiry_year: str
    cvv: str
    card_holder_name: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class CreateOrderRequest:
    session_id: str
    merchant_id: str
    merchant_category: str
    cart_total_paisa: int
    merchant_order_reference: str
    customer_email: str
    customer_phone: str
    customer_first_name: str
    customer_last_name: str | None
    redirect_url: str | None
    selected_offer: CheckoutSelection
    product_details: list[OfferDiscoveryProduct]


@dataclass(frozen=True)
class CreatePaymentRequest:
    session_id: str
    merchant_id: str
    order_id: str
    redirect_url: str | None
    customer_email: str
    customer_phone: str
    selected_offer: CheckoutSelection
    payment_details: CardPaymentDetails


@dataclass(frozen=True)
class OfferValidationResult:
    eligible: bool
    source: str
    fallback: bool
    reason: str | None
    message: str
    raw: dict

    def to_dict(self) -> dict:
        return {
            "eligible": self.eligible,
            "source": self.source,
            "fallback": self.fallback,
            "reason": self.reason,
            "message": self.message,
            "raw": self.raw,
        }


@dataclass(frozen=True)
class CheckoutOrderStatus:
    order_id: str
    session_id: str
    merchant_order_reference: str
    status: str
    source: str
    fallback: bool
    reason: str | None
    selected_offer_id: str
    selected_offer_issuer: str
    selected_offer_tenure: int
    payment_id: str | None = None
    payment_status: str | None = None
    challenge_url: str | None = None
    redirect_url: str | None = None
    raw: dict | None = None

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "session_id": self.session_id,
            "merchant_order_reference": self.merchant_order_reference,
            "status": self.status,
            "source": self.source,
            "fallback": self.fallback,
            "reason": self.reason,
            "selected_offer_id": self.selected_offer_id,
            "selected_offer_issuer": self.selected_offer_issuer,
            "selected_offer_tenure": self.selected_offer_tenure,
            "payment_id": self.payment_id,
            "payment_status": self.payment_status,
            "challenge_url": self.challenge_url,
            "redirect_url": self.redirect_url,
            "raw": self.raw or {},
        }


@dataclass(frozen=True)
class WebhookEventRecord:
    order_id: str | None
    event_type: str
    status: str | None
    signature_valid: bool
    source: str
    payload: dict
    headers: dict[str, str]

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "event_type": self.event_type,
            "status": self.status,
            "signature_valid": self.signature_valid,
            "source": self.source,
            "payload": self.payload,
            "headers": self.headers,
        }

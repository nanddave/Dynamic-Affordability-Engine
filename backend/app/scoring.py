from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from backend.app.models import HistoricalRate, Offer, RankedOffer, RankingContext, RankingResult, ScoreBreakdown


LLM_NEAR_TIE_THRESHOLD = 5.0
LLM_TIMEOUT_SECONDS = 3.0
OPENAI_TIEBREAK_MODEL = "gpt-4.1-mini"


def _historical_rate_map(rates: list[HistoricalRate]) -> dict[tuple[str, int], float]:
    return {
        (rate.bank_name, rate.tenure_in_month): min(rate.conversion_rate * 15, 15)
        for rate in rates
    }


def _preferred_tenure(cart_total_paisa: int) -> int:
    if cart_total_paisa < 1_000_000:
        return 3
    if cart_total_paisa < 3_000_000:
        return 6
    return 12


def _stage_one_failure_reason(context: RankingContext, offer: Offer) -> str | None:
    bank_name = context.card_info.bank_name
    if bank_name != "UNKNOWN" and offer.issuer_name != bank_name:
        return "Issuer does not match the detected card bank."
    if context.card_info.card_type == "DEBIT" and not offer.is_debit_emi_issuer:
        return "Offer does not support debit EMI for the detected card."
    if offer.min_amount_paisa > context.cart_total_paisa:
        return "Cart total is below the minimum amount for this offer."
    return None


def _passes_stage_one(context: RankingContext, offer: Offer) -> bool:
    return _stage_one_failure_reason(context, offer) is None


def _score_offer(context: RankingContext, offer: Offer, hist_map: dict[tuple[str, int], float]) -> ScoreBreakdown:
    bank_match = 35 if context.card_info.bank_name != "UNKNOWN" and offer.issuer_name == context.card_info.bank_name else 0
    offer_type = 25 if offer.offer_type == "NO_COST" else 12 if offer.offer_type == "LOW_COST" else 0
    tenure_fit = 20 if offer.tenure_in_month == _preferred_tenure(context.cart_total_paisa) else 0
    historical_rate = hist_map.get((offer.issuer_name, offer.tenure_in_month), 0.0)
    premium_bonus = 5 if context.card_info.card_tier == "PREMIUM" and offer.brand_offer else 0
    return ScoreBreakdown(
        bank_match=bank_match,
        offer_type=offer_type,
        tenure_fit=tenure_fit,
        historical_rate=historical_rate,
        premium_bonus=premium_bonus,
    )


def _finalize_ranked_offers(scored: list[tuple[Offer, ScoreBreakdown]]) -> list[RankedOffer]:
    ranked: list[RankedOffer] = []
    for index, (offer, breakdown) in enumerate(scored, start=1):
        ranked.append(
            RankedOffer(
                offer_id=offer.offer_id,
                issuer_name=offer.issuer_name,
                tenure_in_month=offer.tenure_in_month,
                monthly_installment=offer.monthly_installment,
                no_cost_emi=offer.offer_type == "NO_COST",
                offer_type=offer.offer_type,
                score=round(breakdown.total, 2),
                rank=index,
                default_rank=offer.default_rank,
                scheme_id=offer.scheme_id,
                program_type=offer.program_type,
                score_breakdown=breakdown.to_dict(),
            )
        )
    return ranked


def _llm_stub_reasoning(context: RankingContext, top_two: list[tuple[Offer, ScoreBreakdown]]) -> tuple[str, str]:
    offer_a, breakdown_a = top_two[0]
    offer_b, breakdown_b = top_two[1]

    if (context.hour_of_day or 0) >= 20:
        preferred = min(top_two, key=lambda item: (item[0].monthly_installment, item[0].default_rank))[0]
        reason = (
            f"Near-tie resolved for hour {context.hour_of_day}: favor the lower monthly installment "
            "for late-checkout affordability."
        )
        return preferred.offer_id, reason

    preferred_tenure = _preferred_tenure(context.cart_total_paisa)
    preferred = max(
        top_two,
        key=lambda item: (
            item[0].tenure_in_month == preferred_tenure,
            item[0].offer_type == "NO_COST",
            -item[0].monthly_installment,
            -item[1].total,
        ),
    )[0]
    reason = (
        "Near-tie resolved in favor of the tenure and offer structure that best matches the cart profile."
    )
    return preferred.offer_id, reason


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def _dotenv_values() -> dict[str, str]:
    env_path = _repo_root() / ".env"
    if not env_path.exists():
        return {}
    env_values: dict[str, str] = {}
    for line in env_path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        env_values[key.strip()] = value.strip()
    return env_values


def _openai_api_key() -> str | None:
    return os.environ.get("OPENAI_API_KEY") or _dotenv_values().get("OPENAI_API_KEY")


def _openai_tiebreak_model() -> str:
    return os.environ.get("OPENAI_TIEBREAK_MODEL") or _dotenv_values().get("OPENAI_TIEBREAK_MODEL") or OPENAI_TIEBREAK_MODEL


def _build_openai_client(api_key: str):
    from openai import OpenAI

    return OpenAI(api_key=api_key, timeout=LLM_TIMEOUT_SECONDS)


def _llm_prompt(context: RankingContext, top_two: list[tuple[Offer, ScoreBreakdown]]) -> tuple[str, str]:
    offer_a, breakdown_a = top_two[0]
    offer_b, breakdown_b = top_two[1]
    system_prompt = (
        "You are a payment offer ranking assistant for Pine Labs checkout.\n"
        "Given two near-equal EMI offers, pick the one more likely to convert for this customer.\n"
        'Reply only with valid JSON: {"winner_offer_id": "<id>", "reasoning": "<max 200 chars>"}'
    )
    user_prompt = (
        f"Card: {context.card_info.card_tier} {context.card_info.card_type} from {context.card_info.bank_name}. "
        f"Cart: Rs{int(context.cart_total_paisa / 100)}. Merchant: {context.merchant_category}.\n"
        f"Option A - id: {offer_a.offer_id}, {offer_a.tenure_in_month} months, "
        f"Rs{int(offer_a.monthly_installment / 100)}/mo, {offer_a.offer_type}, score {round(breakdown_a.total, 2)}.\n"
        f"Option B - id: {offer_b.offer_id}, {offer_b.tenure_in_month} months, "
        f"Rs{int(offer_b.monthly_installment / 100)}/mo, {offer_b.offer_type}, score {round(breakdown_b.total, 2)}."
    )
    return system_prompt, user_prompt


def _llm_tiebreak(context: RankingContext, top_two: list[tuple[Offer, ScoreBreakdown]]) -> tuple[str, str]:
    api_key = _openai_api_key()
    if not api_key:
        return _llm_stub_reasoning(context, top_two)

    system_prompt, user_prompt = _llm_prompt(context, top_two)
    valid_offer_ids = {offer.offer_id for offer, _ in top_two}

    try:
        client = _build_openai_client(api_key)
        response = client.chat.completions.create(
            model=_openai_tiebreak_model(),
            max_tokens=120,
            temperature=0,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw_text = (response.choices[0].message.content or "").strip()
        payload = json.loads(raw_text)
        winner_offer_id = str(payload.get("winner_offer_id", "")).strip()
        reasoning = str(payload.get("reasoning", "")).strip()[:200]
        if winner_offer_id not in valid_offer_ids or not reasoning:
            raise ValueError("invalid_llm_payload")
        return winner_offer_id, reasoning
    except Exception:
        return _llm_stub_reasoning(context, top_two)


def rank_offers_with_metadata(context: RankingContext, llm_enabled: bool = False) -> RankingResult:
    eligible_offers = [offer for offer in context.available_offers if _passes_stage_one(context, offer)]
    hist_map = _historical_rate_map(context.historical_rates)

    scored: list[tuple[Offer, ScoreBreakdown]] = [
        (offer, _score_offer(context, offer, hist_map)) for offer in eligible_offers
    ]

    scored.sort(
        key=lambda item: (
            -item[1].total,
            item[0].monthly_installment,
            item[0].issuer_name,
            item[0].tenure_in_month,
        )
    )

    llm_invoked = False
    llm_reasoning: str | None = None
    if llm_enabled and len(scored) >= 2:
        score_gap = abs(scored[0][1].total - scored[1][1].total)
        if score_gap <= LLM_NEAR_TIE_THRESHOLD:
            llm_invoked = True
            preferred_offer_id, llm_reasoning = _llm_tiebreak(context, scored[:2])
            if preferred_offer_id != scored[0][0].offer_id:
                first_index = next(index for index, item in enumerate(scored[:2]) if item[0].offer_id == preferred_offer_id)
                scored = [scored[first_index], scored[1 - first_index], *scored[2:]]

    return RankingResult(
        offers=_finalize_ranked_offers(scored),
        llm_invoked=llm_invoked,
        llm_reasoning=llm_reasoning,
    )


def rank_offers(context: RankingContext, llm_enabled: bool = False) -> list[RankedOffer]:
    return rank_offers_with_metadata(context, llm_enabled=llm_enabled).offers


def build_emi_option_catalog(context: RankingContext, ranked_offers: list[RankedOffer]) -> list[dict]:
    ranked_map = {offer.offer_id: offer for offer in ranked_offers}
    catalog: list[dict] = []

    for offer in sorted(context.available_offers, key=lambda current_offer: current_offer.default_rank):
        ranked_offer = ranked_map.get(offer.offer_id)
        if ranked_offer is not None:
            status = "recommended" if ranked_offer.rank <= 3 else "available"
            reason = (
                "Included in the top recommendations for this card and cart."
                if status == "recommended"
                else "Eligible for checkout, but ranked below the top three."
            )
            catalog.append(
                {
                    "offer_id": offer.offer_id,
                    "issuer_name": offer.issuer_name,
                    "tenure_in_month": offer.tenure_in_month,
                    "monthly_installment": offer.monthly_installment,
                    "offer_type": offer.offer_type,
                    "no_cost_emi": offer.offer_type == "NO_COST",
                    "is_debit_emi_issuer": offer.is_debit_emi_issuer,
                    "status": status,
                    "reason": reason,
                    "personalized_rank": ranked_offer.rank,
                    "default_rank": offer.default_rank,
                    "score": ranked_offer.score,
                    "scheme_id": offer.scheme_id,
                    "program_type": offer.program_type,
                    "score_breakdown": ranked_offer.score_breakdown,
                }
            )
            continue

        catalog.append(
            {
                "offer_id": offer.offer_id,
                "issuer_name": offer.issuer_name,
                "tenure_in_month": offer.tenure_in_month,
                "monthly_installment": offer.monthly_installment,
                "offer_type": offer.offer_type,
                "no_cost_emi": offer.offer_type == "NO_COST",
                "is_debit_emi_issuer": offer.is_debit_emi_issuer,
                "status": "filtered_out",
                "reason": _stage_one_failure_reason(context, offer),
                "personalized_rank": None,
                "default_rank": offer.default_rank,
                "score": None,
                "scheme_id": offer.scheme_id,
                "program_type": offer.program_type,
                "score_breakdown": None,
            }
        )

    return catalog

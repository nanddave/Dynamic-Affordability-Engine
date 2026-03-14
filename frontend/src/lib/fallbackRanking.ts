import type { CardContext, EmiOption, RankOffersResponse, RankedOffer } from "../types";


type BuildFallbackRankingInput = {
  sessionId: string;
  hourOfDay: number;
  cardContext: CardContext;
  cartTotalPaisa: number;
};


function buildOffer(
  issuerName: string,
  tenureInMonth: number,
  offerType: "NO_COST" | "LOW_COST" | "STANDARD",
  rank: number,
  monthlyInstallment: number,
): RankedOffer {
  const offerTypeScore = offerType === "NO_COST" ? 25 : offerType === "LOW_COST" ? 12 : 0;
  const score = 70 - ((rank - 1) * 8) + offerTypeScore;
  return {
    offer_id: `${issuerName}-${tenureInMonth}-${offerType}`.toLowerCase().replaceAll(" ", "-"),
    issuer_name: issuerName,
    tenure_in_month: tenureInMonth,
    monthly_installment: monthlyInstallment,
    no_cost_emi: offerType === "NO_COST",
    offer_type: offerType,
    score,
    rank,
    default_rank: rank,
    scheme_id: `LOCAL-${issuerName}-${tenureInMonth}`.toUpperCase().replaceAll(" ", "-"),
    program_type: "EMI",
    score_breakdown: {
      bank_match: rank === 1 ? 35 : 0,
      offer_type: offerTypeScore,
      tenure_fit: tenureInMonth === 6 ? 20 : 0,
      historical_rate: rank === 1 ? 10 : 6 - rank,
      premium_bonus: 0,
      total: score
    }
  };
}


function buildOptions(offers: RankedOffer[]): EmiOption[] {
  return offers.map((offer, index) => ({
    offer_id: offer.offer_id,
    issuer_name: offer.issuer_name,
    tenure_in_month: offer.tenure_in_month,
    monthly_installment: offer.monthly_installment,
    offer_type: offer.offer_type,
    no_cost_emi: offer.no_cost_emi,
    is_debit_emi_issuer: true,
    status: index < 3 ? "recommended" : "available",
    reason: "Local fallback preserved the default EMI order while the live ranking request timed out.",
    personalized_rank: offer.rank,
    default_rank: offer.default_rank,
    score: offer.score,
    scheme_id: offer.scheme_id,
    program_type: offer.program_type,
    score_breakdown: offer.score_breakdown
  }));
}


export function buildLocalFallbackRanking({
  sessionId,
  hourOfDay,
  cardContext,
  cartTotalPaisa
}: BuildFallbackRankingInput): RankOffersResponse {
  const monthlyBase = Math.max(Math.round(cartTotalPaisa / 6), 75_000);
  const companionIssuers = {
    "HDFC BANK": ["BAJAJ FINSERV", "ICICI BANK"],
    "ICICI BANK": ["HDFC BANK", "BAJAJ FINSERV"],
    "AXIS BANK": ["ICICI BANK", "HDFC BANK"],
    UNKNOWN: ["HDFC BANK", "ICICI BANK"]
  } as const;
  const peers = companionIssuers[cardContext.bank_name as keyof typeof companionIssuers] ?? companionIssuers.UNKNOWN;
  const offers = [
    buildOffer(cardContext.bank_name, 6, "NO_COST", 1, monthlyBase),
    buildOffer(peers[0], 6, "LOW_COST", 2, monthlyBase + 5_000),
    buildOffer(peers[1], 12, "STANDARD", 3, Math.round(cartTotalPaisa / 12)),
  ];

  return {
    session_id: sessionId,
    ranked_offers: offers,
    top_recommendations: offers,
    all_emi_options: buildOptions(offers),
    card_context: cardContext,
    fallback: true,
    fallback_reason: "timeout",
    latency_ms: 200,
    source: "fixture",
    hour_of_day: hourOfDay,
    llm_invoked: false,
    llm_reasoning: "Local 200ms timeout fallback used the Pine Labs default order to keep checkout moving."
  };
}

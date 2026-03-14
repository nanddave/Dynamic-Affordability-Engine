export type RankedOffer = {
  offer_id: string;
  issuer_name: string;
  tenure_in_month: number;
  monthly_installment: number;
  no_cost_emi: boolean;
  offer_type: string;
  score: number;
  rank: number;
  default_rank: number;
  scheme_id: string;
  program_type: string;
  score_breakdown: {
    bank_match: number;
    offer_type: number;
    tenure_fit: number;
    historical_rate: number;
    premium_bonus: number;
    total: number;
  };
};

export type EmiOption = {
  offer_id: string;
  issuer_name: string;
  tenure_in_month: number;
  monthly_installment: number;
  offer_type: string;
  no_cost_emi: boolean;
  is_debit_emi_issuer: boolean;
  status: "recommended" | "available" | "filtered_out";
  reason: string | null;
  personalized_rank: number | null;
  default_rank: number;
  score: number | null;
  scheme_id: string;
  program_type: string;
  score_breakdown: RankedOffer["score_breakdown"] | null;
};

export type CardContext = {
  bank_name: string;
  card_type: string;
  card_tier: string;
  card_network: string;
};

export type RankOffersResponse = {
  session_id: string;
  ranked_offers: RankedOffer[];
  top_recommendations: RankedOffer[];
  all_emi_options: EmiOption[];
  card_context: CardContext;
  fallback: boolean;
  fallback_reason: string | null;
  latency_ms: number;
  source: "live" | "fixture";
  hour_of_day: number | null;
  llm_invoked: boolean;
  llm_reasoning: string | null;
};

export type AnalyticsSummary = {
  total_sessions: number;
  emi_conversion_rate: number;
  top_converting_offer: { issuer: string; tenure: number } | null;
  fallback_rate: number;
  avg_score_rank1: number;
  llm_invocation_rate: number;
  period_days: number;
  before_after_benchmark: {
    personalized_emi_rate: number;
    default_order_emi_rate: number;
    uplift_rate: number;
    switched_offer_rate: number;
    sample_size: number;
  };
  sample_reasonings: string[];
  recent_sessions: Array<{
    session_id: string;
    merchant_id: string;
    bank_name: string;
    fallback_mode: boolean;
    hour_of_day?: number | null;
    llm_invoked?: boolean;
    ranked_offers: RankedOffer[];
  }>;
};

export type OfferValidationResponse = {
  eligible: boolean;
  source: string;
  fallback: boolean;
  reason: string | null;
  message: string;
  raw: Record<string, unknown>;
};

export type CheckoutOrderResponse = {
  order_id: string;
  session_id: string;
  merchant_order_reference: string;
  status: string;
  source: string;
  fallback: boolean;
  reason: string | null;
  selected_offer_id: string;
  selected_offer_issuer: string;
  selected_offer_tenure: number;
  payment_id: string | null;
  payment_status: string | null;
  challenge_url: string | null;
  redirect_url: string | null;
  raw: Record<string, unknown>;
};

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CheckoutPage } from "../components/CheckoutPage";


const rankedResponse = {
  session_id: "demo-session-1",
  fallback: false,
  latency_ms: 120,
  source: "live" as const,
  hour_of_day: 14,
  llm_invoked: false,
  llm_reasoning: null,
  card_context: {
    bank_name: "HDFC BANK",
    card_type: "CREDIT",
    card_tier: "PREMIUM",
    card_network: "VISA"
  },
  ranked_offers: [
    {
      offer_id: "hdfc-6",
      issuer_name: "HDFC BANK",
      tenure_in_month: 6,
      monthly_installment: 300000,
      no_cost_emi: true,
      offer_type: "NO_COST",
      score: 95.5,
      rank: 1,
      default_rank: 2,
      scheme_id: "SCH-HDFC-6-NC",
      program_type: "EMI",
      score_breakdown: {
        bank_match: 35,
        offer_type: 25,
        tenure_fit: 20,
        historical_rate: 10.5,
        premium_bonus: 5,
        total: 95.5
      }
    },
    {
      offer_id: "bajaj-6",
      issuer_name: "BAJAJ FINSERV",
      tenure_in_month: 6,
      monthly_installment: 305000,
      no_cost_emi: false,
      offer_type: "LOW_COST",
      score: 32,
      rank: 2,
      default_rank: 1,
      scheme_id: "SCH-BAJAJ-6-LC",
      program_type: "EMI",
      score_breakdown: {
        bank_match: 0,
        offer_type: 12,
        tenure_fit: 20,
        historical_rate: 0,
        premium_bonus: 0,
        total: 32
      }
    }
  ],
  top_recommendations: [],
  all_emi_options: [
    {
      offer_id: "hdfc-6",
      issuer_name: "HDFC BANK",
      tenure_in_month: 6,
      monthly_installment: 300000,
      no_cost_emi: true,
      is_debit_emi_issuer: false,
      offer_type: "NO_COST",
      status: "recommended" as const,
      reason: "Included in the top recommendations for this card and cart.",
      personalized_rank: 1,
      default_rank: 2,
      score: 95.5,
      scheme_id: "SCH-HDFC-6-NC",
      program_type: "EMI",
      score_breakdown: {
        bank_match: 35,
        offer_type: 25,
        tenure_fit: 20,
        historical_rate: 10.5,
        premium_bonus: 5,
        total: 95.5
      }
    },
    {
      offer_id: "bajaj-6",
      issuer_name: "BAJAJ FINSERV",
      tenure_in_month: 6,
      monthly_installment: 305000,
      no_cost_emi: false,
      is_debit_emi_issuer: true,
      offer_type: "LOW_COST",
      status: "filtered_out" as const,
      reason: "Issuer does not match the detected card bank.",
      personalized_rank: null,
      default_rank: 1,
      score: null,
      scheme_id: "SCH-BAJAJ-6-LC",
      program_type: "EMI",
      score_breakdown: null
    }
  ]
};


describe("before/after toggle", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          pine_mode: "fixture",
          pine_env: "uat",
          has_client_id: false,
          has_client_secret: false,
          has_merchant_id: false
        })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => rankedResponse
      }) as unknown as typeof fetch;
  });

  it("uses the same session context but lets the judge switch ordering", async () => {
    const user = userEvent.setup();
    render(<CheckoutPage />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /Top 3 recommendations/i })).toBeInTheDocument()
    );

    const personalizedHeading = screen.getByRole("heading", { name: /Top 3 recommendations/i });
    expect(personalizedHeading).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /pine labs default order/i }));
    expect(screen.getByRole("heading", { name: /Default EMI order/i })).toBeInTheDocument();

    expect(screen.getAllByText(/BAJAJ FINSERV/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/default #1/i)).toBeInTheDocument();
  });
});

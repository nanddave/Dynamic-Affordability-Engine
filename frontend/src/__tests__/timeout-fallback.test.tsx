import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { buildTimeoutFallbackRanking, CheckoutPage } from "../components/CheckoutPage";


describe("ranking response handling", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("waits for the backend response instead of replacing it with a synthetic 200ms fallback", async () => {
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
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            window.setTimeout(
              () =>
                resolve({
                  ok: true,
                  json: async () => ({
                    session_id: "demo-session-1",
                    fallback: false,
                    fallback_reason: null,
                    latency_ms: 260,
                    source: "live",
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
                        default_rank: 3,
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
                      }
                    ],
                    top_recommendations: [],
                    all_emi_options: [
                      {
                        offer_id: "bajaj-6",
                        issuer_name: "BAJAJ FINSERV",
                        tenure_in_month: 6,
                        monthly_installment: 305000,
                        no_cost_emi: false,
                        is_debit_emi_issuer: true,
                        offer_type: "LOW_COST",
                        status: "filtered_out",
                        reason: "Issuer does not match the detected card bank.",
                        personalized_rank: null,
                        default_rank: 1,
                        score: null,
                        scheme_id: "SCH-BAJAJ-6-LC",
                        program_type: "EMI",
                        score_breakdown: null
                      },
                      {
                        offer_id: "hdfc-6",
                        issuer_name: "HDFC BANK",
                        tenure_in_month: 6,
                        monthly_installment: 300000,
                        no_cost_emi: true,
                        is_debit_emi_issuer: false,
                        offer_type: "NO_COST",
                        status: "recommended",
                        reason: "Included in the top recommendations for this card and cart.",
                        personalized_rank: 1,
                        default_rank: 3,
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
                      }
                    ]
                  })
                }),
              260
            );
          })
      ) as unknown as typeof fetch;

    render(<CheckoutPage />);

    fireEvent.click(screen.getByRole("button", { name: /re-rank/i }));

    expect(await screen.findByRole("button", { name: /default pine labs order/i })).toBeInTheDocument();
    expect(screen.queryByText(/Ranking crossed the 200ms budget/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /default pine labs order/i }));

    expect(screen.getByText(/BAJAJ FINSERV/i)).toBeInTheDocument();
    expect(screen.getByText(/Filtered by engine/i)).toBeInTheDocument();
  });

  it("builds timeout fallback offers from the latest cart total override", () => {
    const fallback = buildTimeoutFallbackRanking({
      scenarioKey: "hdfc",
      sessionId: "session-timeout-1",
      hourOfDay: 14,
      cartTotalPaisa: 4_500_000
    });

    expect(fallback.ranked_offers[0]?.monthly_installment).toBe(750000);
    expect(fallback.ranked_offers[2]?.monthly_installment).toBe(375000);
  });
});

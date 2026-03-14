import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CheckoutPage } from "../components/CheckoutPage";


describe("outcome actions", () => {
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
        json: async () => ({
          session_id: "demo-session-1",
          fallback: false,
          latency_ms: 110,
          source: "fixture",
          hour_of_day: 13,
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
              score: 92.5,
              rank: 2,
              default_rank: 1,
              scheme_id: "SCH-BAJAJ-6-LC",
              program_type: "EMI",
              score_breakdown: {
                bank_match: 35,
                offer_type: 12,
                tenure_fit: 20,
                historical_rate: 20.5,
                premium_bonus: 5,
                total: 92.5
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
              status: "available" as const,
              reason: "Eligible for checkout, but ranked below the top three.",
              personalized_rank: 2,
              default_rank: 1,
              score: 92.5,
              scheme_id: "SCH-BAJAJ-6-LC",
              program_type: "EMI",
              score_breakdown: {
                bank_match: 35,
                offer_type: 12,
                tenure_fit: 20,
                historical_rate: 20.5,
                premium_bonus: 5,
                total: 92.5
              }
            }
          ]
        })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ ok: true })
      }) as unknown as typeof fetch;
  });

  it("logs the exact EMI offer selected by the customer", async () => {
    const user = userEvent.setup();
    const onOutcomeLogged = vi.fn();
    render(<CheckoutPage onOutcomeLogged={onOutcomeLogged} />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));
    await screen.findByRole("heading", { name: /Top 3 recommendations/i });

    await user.click(screen.getByRole("radio", { name: /bajaj finserv 6 months/i }));
    await user.click(screen.getByRole("button", { name: /customer chose emi/i }));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenLastCalledWith(
        "/api/log-outcome",
        expect.objectContaining({
          method: "POST"
        })
      );
    });
    expect(vi.mocked(global.fetch).mock.calls.at(-1)?.[1]).toEqual(
      expect.objectContaining({
        body: JSON.stringify({
          session_id: "demo-session-1",
          offer_selected_rank: 2,
          offer_selected_issuer: "BAJAJ FINSERV",
          offer_selected_tenure: 6,
          payment_method_used: "EMI"
        })
      })
    );
    expect(onOutcomeLogged).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent(/Outcome logged as EMI/i);
  });
});

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CheckoutPage } from "../components/CheckoutPage";


describe("checkout handoff", () => {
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
          has_merchant_id: false,
          has_webhook_secret: false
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
              offer_id: "1563",
              issuer_name: "HDFC BANK",
              tenure_in_month: 3,
              monthly_installment: 600000,
              no_cost_emi: true,
              offer_type: "NO_COST",
              score: 95.5,
              rank: 1,
              default_rank: 2,
              scheme_id: "63813",
              program_type: "BANK_EMI",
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
              offer_id: "1563",
              issuer_name: "HDFC BANK",
              tenure_in_month: 3,
              monthly_installment: 600000,
              no_cost_emi: true,
              is_debit_emi_issuer: false,
              offer_type: "NO_COST",
              status: "recommended" as const,
              reason: "Included in the top recommendations for this card and cart.",
              personalized_rank: 1,
              default_rank: 2,
              score: 95.5,
              scheme_id: "63813",
              program_type: "BANK_EMI",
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
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          eligible: true,
          source: "fixture",
          fallback: false,
          reason: null,
          message: "Offer validated",
          raw: {}
        })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          order_id: "fixture-order-demo-session-1",
          session_id: "demo-session-1",
          merchant_order_reference: "demo-session-1-1563",
          status: "CREATED",
          source: "fixture",
          fallback: false,
          reason: null,
          selected_offer_id: "1563",
          selected_offer_issuer: "HDFC BANK",
          selected_offer_tenure: 3,
          payment_id: null,
          payment_status: null,
          challenge_url: null,
          redirect_url: "https://merchant.example.com/return",
          raw: {}
        })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          order_id: "fixture-order-demo-session-1",
          session_id: "demo-session-1",
          merchant_order_reference: "demo-session-1-1563",
          status: "PENDING_PAYMENT",
          source: "fixture",
          fallback: false,
          reason: null,
          selected_offer_id: "1563",
          selected_offer_issuer: "HDFC BANK",
          selected_offer_tenure: 3,
          payment_id: "fixture-payment-demo-session-1",
          payment_status: "REQUIRES_ACTION",
          challenge_url: "https://demo.pinelabs.local/challenge/fixture-order-demo-session-1",
          redirect_url: "https://merchant.example.com/return",
          raw: {}
        })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          order_id: "fixture-order-demo-session-1",
          session_id: "demo-session-1",
          merchant_order_reference: "demo-session-1-1563",
          status: "AUTHORIZED",
          source: "fixture",
          fallback: false,
          reason: null,
          selected_offer_id: "1563",
          selected_offer_issuer: "HDFC BANK",
          selected_offer_tenure: 3,
          payment_id: "fixture-payment-demo-session-1",
          payment_status: "AUTHORIZED",
          challenge_url: "https://demo.pinelabs.local/challenge/fixture-order-demo-session-1",
          redirect_url: "https://merchant.example.com/return",
          raw: {}
        })
      }) as unknown as typeof fetch;
  });

  it("runs the Pine checkout handoff after ranking", async () => {
    const user = userEvent.setup();
    render(<CheckoutPage />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));
    await screen.findByRole("heading", { name: /Top 3 recommendations/i });

    await user.click(screen.getByRole("button", { name: /proceed to pine checkout/i }));

    await waitFor(() => {
      expect(vi.mocked(global.fetch).mock.calls.some(([url]) => url === "/api/checkout/validate-offer")).toBe(true);
      expect(vi.mocked(global.fetch).mock.calls.some(([url]) => url === "/api/checkout/create-order")).toBe(true);
      expect(vi.mocked(global.fetch).mock.calls.some(([url]) => url === "/api/checkout/create-payment")).toBe(true);
      expect(
        vi.mocked(global.fetch).mock.calls.some(([url]) => url === "/api/checkout/orders/fixture-order-demo-session-1")
      ).toBe(true);
    });

    expect(await screen.findByText(/Order ID/i)).toBeInTheDocument();
    expect(screen.getByText("fixture-order-demo-session-1")).toBeInTheDocument();
    expect(screen.getAllByText("AUTHORIZED").length).toBeGreaterThan(0);
    expect(screen.getByText(/Offer validated/i)).toBeInTheDocument();
  });
});

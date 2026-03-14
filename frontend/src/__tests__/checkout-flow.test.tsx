import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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


describe("CheckoutPage", () => {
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

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("analyzes the selected sandbox card and renders personalized offers", async () => {
    const user = userEvent.setup();
    render(<CheckoutPage />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));

    await waitFor(() => {
      const rankCalls = vi
        .mocked(global.fetch)
        .mock.calls.filter(([url]) => url === "/api/rank-offers");
      expect(rankCalls).toHaveLength(1);
    });
    expect(global.fetch).toHaveBeenCalledWith(
      "/api/rank-offers",
      expect.objectContaining({
        method: "POST"
      })
    );

    expect(await screen.findByRole("heading", { name: /Top 3 recommendations/i })).toBeInTheDocument();
    expect(screen.getByText(/Detected card: HDFC BANK/i)).toBeInTheDocument();
    expect(screen.getByText(/Moved up from default #2 because it matched this checkout better/i)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Full EMI list/i })).toBeInTheDocument();
    expect(screen.getByText(/Mode: fixture \/ uat/i)).toBeInTheDocument();
  });

  it("supports the Axis Bank demo path", async () => {
    const user = userEvent.setup();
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
          ...rankedResponse,
          session_id: "demo-session-axis",
          card_context: {
            bank_name: "AXIS BANK",
            card_type: "DEBIT",
            card_tier: "CLASSIC",
            card_network: "VISA"
          },
          ranked_offers: [
            {
              ...rankedResponse.ranked_offers[0],
              offer_id: "axis-6",
              issuer_name: "AXIS BANK",
              score: 88.25
            }
          ],
          all_emi_options: [
            {
              ...rankedResponse.all_emi_options[0],
              offer_id: "axis-6",
              issuer_name: "AXIS BANK",
              score: 88.25
            }
          ]
        })
      }) as unknown as typeof fetch;

    render(<CheckoutPage />);

    await user.click(screen.getAllByRole("button", { name: /axis bank demo card/i })[0]);

    await waitFor(() => {
      const rankCall = vi.mocked(global.fetch).mock.calls.find(([url]) => url === "/api/rank-offers");
      expect(rankCall).toBeTruthy();
      expect(rankCall?.[1]).toEqual(
        expect.objectContaining({
          body: expect.stringContaining('"bin":"411111"')
        })
      );
    });

    expect(await screen.findByText(/Detected card: AXIS BANK/i)).toBeInTheDocument();
  });

  it("supports cart presets, rupee display, and debounced cart re-ranking", async () => {
    const user = userEvent.setup();
    render(<CheckoutPage />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));
    await waitFor(() => {
      expect(
        vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers")
      ).toHaveLength(1);
    });

    await user.click(screen.getByRole("button", { name: "₹45,000" }));

    await waitFor(() => {
      const rankCalls = vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers");
      expect(rankCalls).toHaveLength(2);
      expect(String(rankCalls[1]?.[1]?.body)).toContain('"cart_total_paisa":4500000');
    });

    const cartInput = screen.getByLabelText(/Cart total \(₹\)/i);
    fireEvent.change(cartInput, { target: { value: "7000" } });

    expect(
      vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers")
    ).toHaveLength(2);

    await act(async () => {
      await new Promise((resolve) => window.setTimeout(resolve, 450));
    });

    await waitFor(() => {
      const rankCalls = vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers");
      expect(rankCalls.length).toBeGreaterThanOrEqual(3);
      expect(
        rankCalls.some((call) => String(call[1]?.body).includes('"cart_total_paisa":700000'))
      ).toBe(true);
    });
  });

  it("supports merchant category preset buttons and forces re-analysis", async () => {
    const user = userEvent.setup();
    render(<CheckoutPage />);

    await user.click(screen.getByRole("button", { name: /analyze card/i }));
    await waitFor(() => {
      expect(
        vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers")
      ).toHaveLength(1);
    });

    await user.click(screen.getByRole("button", { name: /Jewellery/i }));

    await waitFor(() => {
      const rankCalls = vi.mocked(global.fetch).mock.calls.filter(([url]) => url === "/api/rank-offers");
      expect(rankCalls).toHaveLength(2);
      expect(String(rankCalls[1]?.[1]?.body)).toContain('"merchant_category":"JEWELLERY"');
    });
  });
});

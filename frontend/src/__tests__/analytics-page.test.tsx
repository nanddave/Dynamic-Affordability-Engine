import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AnalyticsPage } from "../components/AnalyticsPage";


describe("AnalyticsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        total_sessions: 12,
        emi_conversion_rate: 0.25,
        top_converting_offer: {
          issuer: "HDFC BANK",
          tenure: 6
        },
        fallback_rate: 0.08,
        avg_score_rank1: 93.88,
        llm_invocation_rate: 0.33,
        period_days: 7,
        before_after_benchmark: {
          personalized_emi_rate: 0.42,
          default_order_emi_rate: 0.17,
          uplift_rate: 0.25,
          switched_offer_rate: 0.5,
          sample_size: 12
        },
        sample_reasonings: ["Preferred HDFC no-cost plan"],
        recent_sessions: [
          {
            session_id: "session-1",
            merchant_id: "demo-electronics-001",
            bank_name: "HDFC BANK",
            fallback_mode: false,
            ranked_offers: []
          }
        ]
      })
    }) as unknown as typeof fetch;
  });

  it("renders summary cards, top offer, and recent session data", async () => {
    render(<AnalyticsPage />);

    expect(await screen.findByText(/^12$/i)).toBeInTheDocument();
    expect(screen.getByText(/Total sessions/i)).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/Analytics refreshed/i);
    expect(screen.getByText(/EMI conversion rate/i)).toBeInTheDocument();
    expect(screen.getByText(/^25.0%$/i)).toBeInTheDocument();
    expect(screen.getByText(/Avg rank #1 score/i)).toBeInTheDocument();
    expect(screen.getByText(/^93.88$/i)).toBeInTheDocument();
    expect(screen.getByText(/Before vs after/i)).toBeInTheDocument();
    expect(screen.getAllByText(/42.0%/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/17.0%/i).length).toBeGreaterThan(0);
    expect(screen.getByLabelText(/Before vs after benchmark chart/i)).toBeInTheDocument();
    expect(screen.getByText(/\+25.0 pts uplift/i)).toBeInTheDocument();
    expect(screen.getByText(/HDFC BANK 6m/i)).toBeInTheDocument();
    expect(screen.getByText(/Preferred HDFC no-cost plan/i)).toBeInTheDocument();
    expect(screen.getByText(/^HDFC BANK$/i)).toBeInTheDocument();
  });
});

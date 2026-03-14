import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PopupRenderer } from "../components/PopupRenderer";


const offers = [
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
  }
];

const allOptions = [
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
    score_breakdown: offers[0].score_breakdown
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
];


describe("PopupRenderer", () => {
  it("renders rank badges and score breakdown", () => {
    render(
      <PopupRenderer
        offers={offers}
        allOptions={allOptions}
        cardContext={{
          bank_name: "HDFC BANK",
          card_type: "CREDIT",
          card_tier: "PREMIUM",
          card_network: "VISA"
        }}
        fallback={false}
        mode="personalized"
        selectedOfferId="hdfc-6"
        onSelectOffer={() => undefined}
      />
    );
    expect(screen.getByText(/Top 3 recommendations/i)).toBeInTheDocument();
    expect(screen.getByText(/Detected card: HDFC BANK/i)).toBeInTheDocument();
    expect(screen.getByText(/₹3,000 \/ month/i)).toBeInTheDocument();
    expect(screen.getByText(/Full EMI list/i)).toBeInTheDocument();
    expect(screen.getByText(/Issuer does not match the detected card bank/i)).toBeInTheDocument();
  });

  it("renders fallback state clearly", () => {
    render(
      <PopupRenderer
        offers={offers}
        allOptions={allOptions}
        cardContext={{
          bank_name: "HDFC BANK",
          card_type: "CREDIT",
          card_tier: "PREMIUM",
          card_network: "VISA"
        }}
        fallback
        mode="personalized"
        selectedOfferId="hdfc-6"
        onSelectOffer={() => undefined}
      />
    );
    expect(screen.getByRole("status")).toHaveTextContent(/Fallback mode active/i);
  });
});

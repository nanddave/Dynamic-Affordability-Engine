import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PaymentOptionsPanel } from "../components/PaymentOptionsPanel";


describe("PaymentOptionsPanel", () => {
  it("renders payment families, EMI offer types, and sandbox card references", () => {
    render(<PaymentOptionsPanel />);

    expect(screen.getByRole("heading", { name: /All payment methods available/i })).toBeInTheDocument();
    expect(screen.getByText(/^Cards$/i)).toBeInTheDocument();
    expect(screen.getAllByText(/^UPI$/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/No-Cost EMI/i)).toBeInTheDocument();
    expect(screen.getByText(/Standard EMI/i)).toBeInTheDocument();
    expect(screen.getByText(/HDFC EMI Mastercard/i)).toBeInTheDocument();
    expect(screen.getByText(/4375 5120 0000 0003/i)).toBeInTheDocument();
  });
});

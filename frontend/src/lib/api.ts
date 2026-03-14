import type {
  AnalyticsSummary,
  CheckoutOrderResponse,
  OfferValidationResponse,
  RankOffersResponse
} from "../types";

type RankOffersPayload = {
  bin: string;
  cart_total_paisa: number;
  merchant_id: string;
  merchant_category: string;
  device_type: string;
  session_id: string;
  hour_of_day?: number;
  product_details: Array<{ product_code: string; product_amount: number }>;
};

export async function fetchRankedOffers(
  payload: RankOffersPayload,
  options?: { signal?: AbortSignal }
): Promise<RankOffersResponse> {
  const response = await fetch("/api/rank-offers", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload),
    signal: options?.signal
  });
  if (!response.ok) {
    throw new Error("Failed to rank offers");
  }
  return response.json();
}

export async function fetchAnalyticsSummary(): Promise<AnalyticsSummary> {
  const response = await fetch("/api/analytics/summary");
  if (!response.ok) {
    throw new Error("Failed to load analytics");
  }
  return response.json();
}

export async function logOutcome(payload: {
  session_id: string;
  offer_selected_rank: number | null;
  offer_selected_issuer: string | null;
  offer_selected_tenure: number | null;
  payment_method_used: "EMI" | "FULL" | "ABANDONED";
}): Promise<void> {
  const response = await fetch("/api/log-outcome", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    throw new Error("Failed to log outcome");
  }
}

export async function fetchConfigStatus(): Promise<{
  pine_mode: string;
  pine_env: string;
  has_client_id: boolean;
  has_client_secret: boolean;
  has_merchant_id: boolean;
  has_webhook_secret: boolean;
}> {
  const response = await fetch("/api/config/status");
  if (!response.ok) {
    throw new Error("Failed to load config status");
  }
  return response.json();
}

export async function validateCheckoutOffer(payload: {
  session_id: string;
  merchant_id: string;
  merchant_category: string;
  cart_total_paisa: number;
  card_number: string;
  product_details: Array<{ product_code: string; product_amount: number }>;
  selected_offer: {
    offer_id: string;
    scheme_id: string;
    issuer_name: string;
    tenure_in_month: number;
    offer_type: string;
    program_type: string;
  };
}): Promise<OfferValidationResponse> {
  const response = await fetch("/api/checkout/validate-offer", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    throw new Error("Failed to validate offer");
  }
  return response.json();
}

export async function createCheckoutOrder(payload: {
  session_id: string;
  merchant_id: string;
  merchant_category: string;
  cart_total_paisa: number;
  merchant_order_reference?: string;
  redirect_url?: string;
  customer: {
    email: string;
    phone: string;
    first_name: string;
    last_name?: string;
  };
  product_details: Array<{ product_code: string; product_amount: number }>;
  selected_offer: {
    offer_id: string;
    scheme_id: string;
    issuer_name: string;
    tenure_in_month: number;
    offer_type: string;
    program_type: string;
  };
}): Promise<CheckoutOrderResponse> {
  const response = await fetch("/api/checkout/create-order", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    throw new Error("Failed to create order");
  }
  return response.json();
}

export async function createCheckoutPayment(payload: {
  session_id: string;
  merchant_id: string;
  order_id: string;
  redirect_url?: string;
  customer: {
    email: string;
    phone: string;
    first_name: string;
    last_name?: string;
  };
  payment_details: {
    card_number: string;
    expiry_month: string;
    expiry_year: string;
    cvv: string;
    card_holder_name: string;
  };
  selected_offer: {
    offer_id: string;
    scheme_id: string;
    issuer_name: string;
    tenure_in_month: number;
    offer_type: string;
    program_type: string;
  };
}): Promise<CheckoutOrderResponse> {
  const response = await fetch("/api/checkout/create-payment", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    throw new Error("Failed to create payment");
  }
  return response.json();
}

export async function fetchCheckoutOrder(orderId: string): Promise<CheckoutOrderResponse> {
  const response = await fetch(`/api/checkout/orders/${orderId}`);
  if (!response.ok) {
    throw new Error("Failed to fetch order");
  }
  return response.json();
}

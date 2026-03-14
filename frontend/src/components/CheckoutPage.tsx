import { useEffect, useRef, useState } from "react";
import {
  createCheckoutOrder,
  createCheckoutPayment,
  fetchCheckoutOrder,
  fetchConfigStatus,
  fetchRankedOffers,
  logOutcome,
  validateCheckoutOffer,
} from "../lib/api";
import { formatRupeesFromPaisa } from "../lib/currency";
import { buildLocalFallbackRanking } from "../lib/fallbackRanking";
import { nextSessionId } from "../lib/session";
import type {
  CardContext,
  CheckoutOrderResponse,
  OfferValidationResponse,
  RankOffersResponse,
  RankedOffer,
} from "../types";

const DEMO_SCENARIOS = {
  hdfc: {
    label: "HDFC Visa Credit",
    cardNumber: "4000000040001000",
    network: "VISA",
    issuer: "HDFC BANK",
    cardType: "CREDIT",
    cardTier: "PREMIUM",
    helper: "Premium card · No-cost EMI eligible",
    productCode: "LAPTOP-123",
    amount: 1_800_000,
    color: "#0057b8",
  },
  hdfcMastercard: {
    label: "HDFC Mastercard",
    cardNumber: "5241810000000000",
    network: "MASTERCARD",
    issuer: "HDFC BANK",
    cardType: "CREDIT",
    cardTier: "PREMIUM",
    helper: "Same HDFC offers via Mastercard network",
    productCode: "LAPTOP-123",
    amount: 1_800_000,
    color: "#0057b8",
  },
  icici: {
    label: "ICICI Visa Credit",
    cardNumber: "4375512000000003",
    network: "VISA",
    issuer: "ICICI BANK",
    cardType: "CREDIT",
    cardTier: "GOLD",
    helper: "Gold card · Different offer set",
    productCode: "PHONE-456",
    amount: 1_800_000,
    color: "#f96302",
  },
  axis: {
    label: "Axis Debit Card",
    cardNumber: "4111110000000000",
    network: "VISA",
    issuer: "AXIS BANK",
    cardType: "DEBIT",
    cardTier: "CLASSIC",
    helper: "Debit · Shows debit EMI filtering",
    productCode: "TABLET-789",
    amount: 1_800_000,
    color: "#8b0000",
  },
  unknown: {
    label: "Unknown BIN",
    cardNumber: "9999991111222233",
    network: "VISA",
    issuer: "UNKNOWN",
    cardType: "UNKNOWN",
    cardTier: "UNKNOWN",
    helper: "Tests graceful unknown-BIN handling",
    productCode: "WATCH-321",
    amount: 1_800_000,
    color: "#555",
  },
  timeout: {
    label: "Timeout Fallback",
    cardNumber: "0000001111222233",
    network: "MASTERCARD",
    issuer: "UNKNOWN",
    cardType: "CREDIT",
    cardTier: "CLASSIC",
    helper: "Forces safe fallback path",
    productCode: "LAPTOP-123",
    amount: 1_800_000,
    color: "#555",
  },
} as const;

const CART_PRESETS = [
  { label: "₹7,000", value: 700_000 },
  { label: "₹18,000", value: 1_800_000 },
  { label: "₹45,000", value: 4_500_000 },
] as const;

const MERCHANT_CATEGORIES = [
  { label: "Electronics", value: "ELECTRONICS", icon: "💻" },
  { label: "Jewellery", value: "JEWELLERY", icon: "💍" },
  { label: "Apparel", value: "APPAREL", icon: "👗" },
  { label: "Furniture", value: "FURNITURE", icon: "🛋️" },
] as const;

const CART_SLIDER_MIN = 500_000;   // ₹5,000
const CART_SLIDER_MAX = 10_000_000; // ₹1,00,000
const CART_SLIDER_STEP = 100_000;  // ₹1,000

function buildScenarioCardContext(key: keyof typeof DEMO_SCENARIOS): CardContext {
  const s = DEMO_SCENARIOS[key];
  return { bank_name: s.issuer, card_type: s.cardType, card_tier: s.cardTier, card_network: s.network };
}

export function buildTimeoutFallbackRanking(input: {
  scenarioKey: keyof typeof DEMO_SCENARIOS;
  sessionId: string;
  hourOfDay: number;
  cartTotalPaisa: number;
}): RankOffersResponse {
  return buildLocalFallbackRanking({
    sessionId: input.sessionId,
    hourOfDay: input.hourOfDay,
    cardContext: buildScenarioCardContext(input.scenarioKey),
    cartTotalPaisa: input.cartTotalPaisa,
  });
}

function friendlyFallbackReason(reason: string | null | undefined): string {
  if (!reason) return "Showing safe default offers.";
  const map: Record<string, string> = {
    timeout: "Live offers timed out — showing safe defaults.",
    live_timeout: "Live offers timed out — showing safe defaults.",
    auth_failed: "Could not authenticate with Pine Labs — showing offline offers.",
    http_401: "Authentication failed — showing offline offers.",
    http_422: "Card details not accepted by Pine Labs — showing offline offers.",
    http_500: "Pine Labs service error — showing offline offers.",
    empty_live_offers: "No live offers returned — showing curated defaults.",
    fixture: "Running in demo mode with curated offers.",
  };
  return map[reason] ?? `Offline mode: ${reason.replace(/_/g, " ")}.`;
}

type CheckoutPageProps = { onOutcomeLogged?: () => void };

export function CheckoutPage({ onOutcomeLogged }: CheckoutPageProps) {
  const [selectedScenario, setSelectedScenario] = useState<keyof typeof DEMO_SCENARIOS>("hdfc");
  const [cardNumber, setCardNumber] = useState(DEMO_SCENARIOS.hdfc.cardNumber);
  const [merchantId] = useState("demo-electronics-001");
  const [merchantCategory, setMerchantCategory] = useState("ELECTRONICS");
  const [productCode, setProductCode] = useState(DEMO_SCENARIOS.hdfc.productCode);
  const [cartTotalPaisa, setCartTotalPaisa] = useState(DEMO_SCENARIOS.hdfc.amount);
  const [viewMode, setViewMode] = useState<"personalized" | "default">("default");
  const [ranking, setRanking] = useState<RankOffersResponse | null>(null);
  const [selectedOfferId, setSelectedOfferId] = useState<string | null>(null);
  const [lastTriggeredBin, setLastTriggeredBin] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [configStatus, setConfigStatus] = useState<{ pine_mode: string; pine_env: string } | null>(null);
  const [checkoutValidation, setCheckoutValidation] = useState<OfferValidationResponse | null>(null);
  const [checkoutOrder, setCheckoutOrder] = useState<CheckoutOrderResponse | null>(null);
  const [checkoutMessage, setCheckoutMessage] = useState("");
  const [isSubmittingCheckout, setIsSubmittingCheckout] = useState(false);
  const [customerEmail] = useState("demo@example.com");
  const [customerPhone] = useState("9876543210");
  const [customerFirstName] = useState("Demo");
  const [customerLastName] = useState("User");
  const [cardHolderName] = useState("Demo User");
  const [expiryMonth] = useState("12");
  const [expiryYear] = useState("29");
  const [cvv] = useState("123");
  const latestRequestId = useRef(0);
  const cartDebounceId = useRef<number | null>(null);
  const activeRequestController = useRef<AbortController | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchConfigStatus().then(r => {
      if (!cancelled) setConfigStatus({ pine_mode: r.pine_mode, pine_env: r.pine_env });
    });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => () => {
    if (cartDebounceId.current !== null) window.clearTimeout(cartDebounceId.current);
    activeRequestController.current?.abort();
  }, []);

  function applyRanking(result: RankOffersResponse, message: string) {
    resetCheckoutFlow();
    setRanking(result);
    setViewMode("default"); // always start on "before" so the contrast is obvious
    setSelectedOfferId(result.ranked_offers[0]?.offer_id ?? null);
    setStatusMessage(message);
    setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }

  function resetCheckoutFlow() {
    setCheckoutValidation(null);
    setCheckoutOrder(null);
    setCheckoutMessage("");
  }

  function getSelectedOffer(): RankedOffer | null {
    if (!ranking || !selectedOfferId) return null;
    return ranking.ranked_offers.find(o => o.offer_id === selectedOfferId) ?? null;
  }

  function selectedOfferPayload() {
    const o = getSelectedOffer();
    if (!o) return null;
    return { offer_id: o.offer_id, scheme_id: o.scheme_id, issuer_name: o.issuer_name, tenure_in_month: o.tenure_in_month, offer_type: o.offer_type, program_type: o.program_type };
  }

  async function handleProceedToCheckout() {
    if (!ranking) return;
    const selection = selectedOfferPayload();
    const sanitizedCard = cardNumber.replace(/\D/g, "");
    if (!selection) { setCheckoutMessage("Select an EMI offer first."); return; }
    setIsSubmittingCheckout(true);
    try {
      setCheckoutMessage("Validating offer with Pine Labs…");
      const validation = await validateCheckoutOffer({ session_id: ranking.session_id, merchant_id: merchantId, merchant_category: merchantCategory, cart_total_paisa: cartTotalPaisa, card_number: sanitizedCard, product_details: [{ product_code: productCode, product_amount: cartTotalPaisa }], selected_offer: selection });
      setCheckoutValidation(validation);
      if (!validation.eligible) { setCheckoutMessage("Pine Labs marked this offer as ineligible."); return; }
      setCheckoutMessage("Offer validated. Creating order…");
      const order = await createCheckoutOrder({ session_id: ranking.session_id, merchant_id: merchantId, merchant_category: merchantCategory, cart_total_paisa: cartTotalPaisa, merchant_order_reference: `${ranking.session_id}-${selection.offer_id}`, redirect_url: "https://merchant.example.com/return", customer: { email: customerEmail, phone: customerPhone, first_name: customerFirstName, last_name: customerLastName }, product_details: [{ product_code: productCode, product_amount: cartTotalPaisa }], selected_offer: selection });
      setCheckoutOrder(order);
      setCheckoutMessage(`Order ${order.order_id} created. Processing payment…`);
      const payment = await createCheckoutPayment({ session_id: ranking.session_id, merchant_id: merchantId, order_id: order.order_id, redirect_url: "https://merchant.example.com/return", customer: { email: customerEmail, phone: customerPhone, first_name: customerFirstName, last_name: customerLastName }, payment_details: { card_number: sanitizedCard, expiry_month: expiryMonth, expiry_year: expiryYear, cvv, card_holder_name: cardHolderName }, selected_offer: selection });
      setCheckoutOrder(payment);
      const refreshed = await fetchCheckoutOrder(order.order_id);
      setCheckoutOrder(refreshed);
      setCheckoutMessage(refreshed.challenge_url ? "Payment created — issuer challenge ready." : `Order status: ${refreshed.status}`);
    } catch {
      setCheckoutMessage("Checkout handoff failed. Ranking demo still works.");
    } finally {
      setIsSubmittingCheckout(false);
    }
  }

  async function maybeRankOffers(
    nextValue: string,
    opts?: { force?: boolean; scenarioKey?: keyof typeof DEMO_SCENARIOS; merchantCategory?: string; cartTotalPaisa?: number; productCode?: string },
  ) {
    const digits = nextValue.replace(/\D/g, "");
    if (digits.length < 6) { setLastTriggeredBin(null); setRanking(null); setSelectedOfferId(null); setStatusMessage(""); return; }
    const bin = digits.slice(0, 6);
    if (bin === lastTriggeredBin && !opts?.force) return;
    const scenarioKey = opts?.scenarioKey ?? selectedScenario;
    const effectiveCat = opts?.merchantCategory ?? merchantCategory;
    const effectiveCart = opts?.cartTotalPaisa ?? cartTotalPaisa;
    const effectiveProduct = opts?.productCode ?? productCode;
    const sessionId = nextSessionId();
    const hourOfDay = new Date().getHours();
    const reqId = ++latestRequestId.current;
    activeRequestController.current?.abort();
    const controller = new AbortController();
    activeRequestController.current = controller;
    setIsLoading(true);
    setStatusMessage("Analyzing card…");
    setLastTriggeredBin(bin);
    try {
      const result = await fetchRankedOffers(
        {
          bin,
          cart_total_paisa: effectiveCart,
          merchant_id: merchantId,
          merchant_category: effectiveCat,
          device_type: "DESKTOP",
          session_id: sessionId,
          hour_of_day: hourOfDay,
          product_details: [{ product_code: effectiveProduct, product_amount: effectiveCart }],
        },
        { signal: controller.signal },
      );
      if (reqId !== latestRequestId.current || controller.signal.aborted) return;
      applyRanking(
        result,
        result.fallback
          ? friendlyFallbackReason(result.fallback_reason ?? (result.source === "fixture" ? "fixture" : null))
          : `${result.ranked_offers.length} offers ranked in ${result.latency_ms}ms`,
      );
    } catch (err) {
      if (controller.signal.aborted || reqId !== latestRequestId.current) {
        return;
      }
      setRanking(null); setSelectedOfferId(null); setStatusMessage("Could not reach backend. Make sure it is running.");
    } finally {
      if (activeRequestController.current === controller) {
        activeRequestController.current = null;
      }
      if (reqId === latestRequestId.current) setIsLoading(false);
    }
  }

  async function handleOutcome(method: "EMI" | "FULL" | "ABANDONED") {
    if (!ranking) return;
    const winner = method === "EMI" ? getSelectedOffer() : null;
    try {
      await logOutcome({ session_id: ranking.session_id, offer_selected_rank: winner?.rank ?? null, offer_selected_issuer: winner?.issuer_name ?? null, offer_selected_tenure: winner?.tenure_in_month ?? null, payment_method_used: method });
      setStatusMessage(method === "EMI" && winner ? `Logged: EMI with ${winner.issuer_name} ${winner.tenure_in_month}m` : `Logged: ${method}`);
      onOutcomeLogged?.();
    } catch {
      setStatusMessage("Could not log outcome.");
    }
  }

  function scheduleCartRerank(next: number) {
    if (cartDebounceId.current !== null) window.clearTimeout(cartDebounceId.current);
    if (next <= 0) return;
    cartDebounceId.current = window.setTimeout(() => void maybeRankOffers(cardNumber, { force: true, cartTotalPaisa: next }), 400);
  }

  // Personalized view: only ranked/eligible offers, sorted by personalized rank
  const personalizedOffers = ranking
    ? [...ranking.ranked_offers].sort((a, b) => a.rank - b.rank)
    : [];

  // Default (Before) view: ALL offers from all_emi_options sorted by default_rank
  // includes filtered-out ones so you can see what Pine Labs would have shown first
  const defaultViewOffers = ranking
    ? [...ranking.all_emi_options].sort((a, b) => a.default_rank - b.default_rank)
    : [];

  const filteredOut = ranking?.all_emi_options.filter(o => o.status === "filtered_out") ?? [];

  return (
    <div className="checkout-page">
      {/* ── Hero ── */}
      <section className="hero-section">
        <div className="hero-text">
          <div className="eyebrow-tag">Pine Labs Hackathon Demo</div>
          <h1>Dynamic EMI Personalization</h1>
          <p className="hero-sub">
            Watch the engine rank EMI offers in real time based on card BIN, cart value, and conversion history —
            then compare against the default Pine Labs order.
          </p>
        </div>
        <div className="hero-stats">
          <div className="stat-chip">
            <span className="stat-value">&lt;200ms</span>
            <span className="stat-label">Ranking latency</span>
          </div>
          <div className="stat-chip">
            <span className="stat-value">5 signals</span>
            <span className="stat-label">Scoring model</span>
          </div>
          <div className="stat-chip">
            <span className="stat-value">AI tie-break</span>
            <span className="stat-label">Near-tie resolution</span>
          </div>
          {configStatus && (
            <div className="stat-chip stat-chip-mode">
              <span className="stat-value">{configStatus.pine_mode}</span>
              <span className="stat-label">Pine mode · {configStatus.pine_env}</span>
            </div>
          )}
        </div>
      </section>

      {/* ── Step 1: Pick a scenario ── */}
      <section className="step-section">
        <div className="step-header">
          <span className="step-badge">1</span>
          <h2>Choose a test card</h2>
        </div>
        <div className="scenario-grid">
          {(Object.entries(DEMO_SCENARIOS) as [keyof typeof DEMO_SCENARIOS, typeof DEMO_SCENARIOS[keyof typeof DEMO_SCENARIOS]][]).map(([key, s]) => (
            <button
              key={key}
              type="button"
              className={`scenario-card ${selectedScenario === key ? "scenario-card-active" : ""}`}
              style={{ "--scenario-color": s.color } as React.CSSProperties}
              onClick={() => {
                setSelectedScenario(key);
                setCardNumber(s.cardNumber);
                setProductCode(s.productCode);
                setCartTotalPaisa(s.amount);
                setLastTriggeredBin(null);
                setRanking(null);
                setSelectedOfferId(null);
                resetCheckoutFlow();
                void maybeRankOffers(s.cardNumber, { force: true, scenarioKey: key, cartTotalPaisa: s.amount, productCode: s.productCode });
              }}
            >
              <div className="scenario-card-top">
                <span className="scenario-network">{s.network}</span>
                {selectedScenario === key && <span className="scenario-active-dot" />}
              </div>
              <div className="scenario-issuer">{s.issuer.replace(" BANK", "")}</div>
              <div className="scenario-label">{s.label}</div>
              <div className="scenario-helper">{s.helper}</div>
            </button>
          ))}
        </div>
      </section>

      {/* ── Step 2: Configure cart ── */}
      <section className="step-section">
        <div className="step-header">
          <span className="step-badge">2</span>
          <h2>Configure cart</h2>
        </div>

        <div className="config-grid">
          {/* Cart amount slider */}
          <div className="config-card">
            <div className="config-label">Cart total</div>
            <div className="cart-amount-display">{formatRupeesFromPaisa(cartTotalPaisa)}</div>
            <div className="preset-row">
              {CART_PRESETS.map(p => (
                <button
                  key={p.value}
                  type="button"
                  className={`preset-pill ${cartTotalPaisa === p.value ? "preset-pill-active" : ""}`}
                  onClick={() => { setCartTotalPaisa(p.value); scheduleCartRerank(p.value); }}
                >
                  {p.label}
                </button>
              ))}
            </div>
            <input
              type="range"
              className="cart-slider"
              min={CART_SLIDER_MIN}
              max={CART_SLIDER_MAX}
              step={CART_SLIDER_STEP}
              value={cartTotalPaisa}
              onChange={e => {
                const v = Number(e.target.value);
                setCartTotalPaisa(v);
                scheduleCartRerank(v);
              }}
            />
            <div className="slider-labels">
              <span>{formatRupeesFromPaisa(CART_SLIDER_MIN)}</span>
              <span>{formatRupeesFromPaisa(CART_SLIDER_MAX)}</span>
            </div>
          </div>

          {/* Merchant category */}
          <div className="config-card">
            <div className="config-label">Merchant category</div>
            <div className="category-grid">
              {MERCHANT_CATEGORIES.map(c => (
                <button
                  key={c.value}
                  type="button"
                  className={`category-btn ${merchantCategory === c.value ? "category-btn-active" : ""}`}
                  onClick={() => { setMerchantCategory(c.value); void maybeRankOffers(cardNumber, { force: true, merchantCategory: c.value }); }}
                >
                  <span className="category-icon">{c.icon}</span>
                  <span>{c.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Card number override */}
          <div className="config-card">
            <div className="config-label">Card number</div>
            <input
              className="card-input"
              value={cardNumber}
              maxLength={19}
              placeholder="Enter card number…"
              onChange={e => { setCardNumber(e.target.value); void maybeRankOffers(e.target.value); }}
            />
            <p className="input-hint">BIN is captured at digit 6 for real-time personalization</p>
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={() => void maybeRankOffers(cardNumber, { force: true })}
              disabled={isLoading}
            >
              {isLoading ? "Ranking…" : "Re-rank"}
            </button>
          </div>
        </div>
      </section>

      {/* ── Status / Loading indicator ── */}
      {(isLoading || statusMessage) && (
        <div className={`status-bar ${isLoading ? "status-bar-loading" : ""}`}>
          {isLoading && <span className="spinner" />}
          <span>{isLoading ? "Analyzing card and fetching offers…" : statusMessage}</span>
        </div>
      )}

      {/* ── Results ── */}
      {ranking && (
        <div ref={resultsRef}>
          {/* Fallback notice */}
          {ranking.fallback && (
            <div className="fallback-banner">
              <span className="fallback-icon">ℹ️</span>
              <span>{friendlyFallbackReason(ranking.fallback_reason ?? (ranking.source === "fixture" ? "fixture" : null))}</span>
            </div>
          )}

          {/* LLM reasoning */}
          {ranking.llm_reasoning && (
            <div className="llm-banner">
              <div className="llm-banner-header">
                <span className="llm-icon">🤖</span>
                <strong>{ranking.llm_invoked ? "AI Tie-break" : "Ranking note"}</strong>
              </div>
              <p>{ranking.llm_reasoning}</p>
            </div>
          )}

          {/* ── Before / After toggle ── */}
          <section className="step-section">
            <div className="step-header">
              <span className="step-badge">3</span>
              <h2>Before vs After Personalization</h2>
            </div>

            <div className="before-after-toggle">
              <button
                type="button"
                className={`toggle-btn ${viewMode === "default" ? "toggle-btn-active" : ""}`}
                onClick={() => setViewMode("default")}
              >
                <span className="toggle-label-eyebrow">BEFORE</span>
                <span className="toggle-label-main">Default Pine Labs Order</span>
                <span className="toggle-label-sub">Offers as received from API</span>
              </button>
              <div className="toggle-arrow">→</div>
              <button
                type="button"
                className={`toggle-btn ${viewMode === "personalized" ? "toggle-btn-active toggle-btn-personalized" : ""}`}
                onClick={() => setViewMode("personalized")}
              >
                <span className="toggle-label-eyebrow">AFTER</span>
                <span className="toggle-label-main">Personalized Order</span>
                <span className="toggle-label-sub">Re-ranked by our engine</span>
              </button>
            </div>

            {/* Context chip */}
            <div className="context-strip">
              <span className="context-chip">{ranking.card_context.bank_name}</span>
              <span className="context-chip">{ranking.card_context.card_type}</span>
              <span className="context-chip">{ranking.card_context.card_tier}</span>
              <span className="context-chip">{ranking.card_context.card_network}</span>
              <span className="context-chip">{formatRupeesFromPaisa(cartTotalPaisa)}</span>
              <span className="context-chip">{merchantCategory}</span>
              {ranking.latency_ms > 0 && <span className="context-chip context-chip-latency">{ranking.latency_ms}ms</span>}
            </div>

            {/* ── DEFAULT VIEW: all raw offers from Pine including ones that get filtered ── */}
            {viewMode === "default" && (
              <div className="offer-cards">
                {defaultViewOffers.map(offer => {
                  const isFiltered = offer.status === "filtered_out";
                  const isTop = offer.default_rank === 1;
                  return (
                    <div
                      key={offer.offer_id}
                      className={`offer-card ${isTop ? "offer-card-top" : ""} ${isFiltered ? "offer-card-filtered" : ""}`}
                    >
                      <div className="offer-card-rank">#{offer.default_rank}</div>
                      {isTop && !isFiltered && <div className="offer-card-badge">Pine Default #1</div>}
                      {isFiltered && <div className="offer-card-badge offer-card-badge-filtered">Filtered by engine</div>}
                      <div className="offer-issuer">{offer.issuer_name}</div>
                      <div className="offer-monthly">
                        {formatRupeesFromPaisa(offer.monthly_installment)}
                        <span className="offer-per-month">/mo</span>
                      </div>
                      <div className="offer-tenure">{offer.tenure_in_month} months</div>
                      <div className={`offer-type-tag ${offer.no_cost_emi ? "type-no-cost" : offer.offer_type === "LOW_COST" ? "type-low-cost" : "type-standard"}`}>
                        {offer.no_cost_emi ? "No Cost EMI" : offer.offer_type === "LOW_COST" ? "Low Cost EMI" : "Standard EMI"}
                      </div>
                      {isFiltered && offer.reason && (
                        <div className="offer-filter-reason">{offer.reason}</div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {/* ── PERSONALIZED VIEW: only eligible offers ranked by our engine ── */}
            {viewMode === "personalized" && (
              <div className="offer-cards">
                {personalizedOffers.map(offer => {
                  const isTop = offer.rank === 1;
                  const movedUp = offer.rank < offer.default_rank;
                  const movedDown = offer.rank > offer.default_rank;
                  const isSelected = selectedOfferId === offer.offer_id;
                  return (
                    <button
                      key={offer.offer_id}
                      type="button"
                      className={`offer-card ${isTop ? "offer-card-top" : ""} ${isSelected ? "offer-card-selected" : ""}`}
                      onClick={() => { setSelectedOfferId(offer.offer_id); resetCheckoutFlow(); }}
                    >
                      <div className="offer-card-rank">#{offer.rank}</div>
                      {isTop && <div className="offer-card-badge">Top Pick</div>}
                      {movedUp && (
                        <div className="offer-move-tag move-up">↑ from default #{offer.default_rank}</div>
                      )}
                      {movedDown && (
                        <div className="offer-move-tag move-down">↓ from default #{offer.default_rank}</div>
                      )}
                      <div className="offer-issuer">{offer.issuer_name}</div>
                      <div className="offer-monthly">
                        {formatRupeesFromPaisa(offer.monthly_installment)}
                        <span className="offer-per-month">/mo</span>
                      </div>
                      <div className="offer-tenure">{offer.tenure_in_month} months</div>
                      <div className={`offer-type-tag ${offer.no_cost_emi ? "type-no-cost" : offer.offer_type === "LOW_COST" ? "type-low-cost" : "type-standard"}`}>
                        {offer.no_cost_emi ? "No Cost EMI" : offer.offer_type === "LOW_COST" ? "Low Cost EMI" : "Standard EMI"}
                      </div>
                      <div className="offer-score">Score: {offer.score}</div>
                      {isSelected && <div className="offer-selected-label">✓ Selected</div>}
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* ── Step 4: Log outcome ── */}
          <section className="step-section">
            <div className="step-header">
              <span className="step-badge">4</span>
              <h2>Simulate checkout outcome</h2>
            </div>

            {getSelectedOffer() && (
              <div className="selected-offer-summary">
                <div className="sos-label">Selected offer</div>
                <div className="sos-details">
                  <strong>{getSelectedOffer()!.issuer_name}</strong>
                  {" · "}{getSelectedOffer()!.tenure_in_month} months
                  {" · "}{formatRupeesFromPaisa(getSelectedOffer()!.monthly_installment)}/mo
                  {" · "}<span className={getSelectedOffer()!.no_cost_emi ? "text-success" : ""}>
                    {getSelectedOffer()!.no_cost_emi ? "No Cost EMI" : getSelectedOffer()!.offer_type.replace("_", " ")}
                  </span>
                </div>
              </div>
            )}

            <div className="outcome-buttons">
              <button
                type="button"
                className="btn-primary"
                onClick={() => void handleOutcome("EMI")}
                disabled={!selectedOfferId}
              >
                Customer chose EMI
              </button>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void handleOutcome("FULL")}
              >
                Paid in full
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => void handleOutcome("ABANDONED")}
              >
                Abandoned
              </button>
            </div>

            {/* Checkout handoff */}
            <details className="checkout-details">
              <summary className="checkout-summary">Pine Checkout Handoff (validate → order → payment)</summary>
              <div className="checkout-body">
                <div className="checkout-actions">
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => void handleProceedToCheckout()}
                    disabled={!selectedOfferId || isSubmittingCheckout}
                  >
                    {isSubmittingCheckout ? "Processing…" : "Proceed to Pine checkout"}
                  </button>
                  {checkoutOrder && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={async () => {
                        const refreshed = await fetchCheckoutOrder(checkoutOrder.order_id);
                        setCheckoutOrder(refreshed);
                        setCheckoutMessage(`Order ${refreshed.order_id} status: ${refreshed.status}`);
                      }}
                    >
                      Refresh order
                    </button>
                  )}
                </div>
                {checkoutMessage && <p className="checkout-message">{checkoutMessage}</p>}
                {checkoutValidation && (
                  <p className="checkout-hint">
                    Validation: {checkoutValidation.eligible ? "✓ Eligible" : "✗ Ineligible"} — {checkoutValidation.message}
                  </p>
                )}
                {checkoutOrder && (
                  <div className="checkout-order-grid">
                    <div className="checkout-order-item"><span>Order ID</span><strong>{checkoutOrder.order_id}</strong></div>
                    <div className="checkout-order-item"><span>Status</span><strong>{checkoutOrder.status}</strong></div>
                    <div className="checkout-order-item"><span>Payment</span><strong>{checkoutOrder.payment_status ?? "—"}</strong></div>
                    <div className="checkout-order-item"><span>Source</span><strong>{checkoutOrder.source}{checkoutOrder.fallback ? " (fallback)" : ""}</strong></div>
                  </div>
                )}
                {checkoutOrder?.challenge_url && (
                  <a href={checkoutOrder.challenge_url} target="_blank" rel="noreferrer" className="challenge-link">
                    Open issuer challenge →
                  </a>
                )}
              </div>
            </details>
          </section>
        </div>
      )}

      {/* Empty state */}
      {!ranking && !isLoading && (
        <div className="empty-state">
          <div className="empty-icon">💳</div>
          <div className="empty-title">Select a card above to start</div>
          <div className="empty-sub">The engine will rank EMI offers and show you the before vs after comparison</div>
        </div>
      )}
    </div>
  );
}

# Changes PRD — Dynamic Affordability Engine

## What Is Already Done (Do Not Rebuild)

- FastAPI backend: `/api/rank-offers`, `/api/log-outcome`, `/api/analytics/summary`, `/api/config/status` with `/v1/` aliases
- Parallel orchestration of BIN lookup + Pine fetch + historical rates with 150ms shared timeout
- Stage 1 hard filters: bank match, debit eligibility, min amount
- Stage 2 weighted scoring: bank_match 35, offer_type 25, tenure_fit 20, historical_rate 15, premium_bonus 5
- LLM tie-break path wired (`_llm_stub_reasoning` runs when top 2 within 5 points, `llm_invoked` and `llm_reasoning` stored)
- SQLite session + outcome + historical_rates persistence with upsert safety and unique index
- `hour_of_day` in context, request, and session storage
- `llm_invoked` column in sessions table
- Frontend 200ms timeout with `AbortController` and local fallback
- Specific offer selection by the customer before outcome logging (not always rank 1)
- Axis Bank scenario card in the demo UI
- Merchant category and cart total controls in the checkout form
- Before-vs-after benchmark logic in analytics (compares personalized EMI rate vs default-order EMI rate)
- `avg_score_rank1`, `llm_invocation_rate`, `period_days` in analytics response
- `LivePineClient` class exists with token auth, `httpx` calls, and error classification — but is not verified working against UAT

---

## Section 1: Backend — What Needs To Be Fixed

### 1.1 Live Pine Labs Integration

**Current state:** `LivePineClient` exists in `pine_client.py` and is instantiated via `create_pine_client` when credentials are present. Auth URL is `{base_url}/api/auth/v1/token`, offer discovery URL is `{base_url}/api/affordability/v1/offer/discovery`. These URLs are assumptions — not verified against the actual Pine Labs UAT environment for merchant `121296`.

**What needs to happen:**

1. Verify the auth endpoint and payload format against the actual UAT credentials in `.env`. The token request currently sends `client_id`, `client_secret`, `grant_type=client_credentials`. Confirm this matches what `Bd245d8b-89fd-4f06-903a-51978e9f307b` / `68de6c1b54ac48d99ef1852987415cf3` expects.
2. Verify the offer discovery endpoint and request body shape. The internal `_build_offer_discovery_payload` method (not yet read) must produce a payload that matches the Pine Labs affordability API schema. Confirm `merchant_id`, `amount`, and `product_details` field names match.
3. Verify that live responses normalize correctly into `Offer` objects via `normalize_offers`. If the live API returns a different JSON structure than the fixtures, `normalize_offers` will silently produce empty lists.
4. Set `PINE_ENV=uat` in `.env` (already set) and confirm `PINE_BASE_URL` is either absent (uses default `https://pluraluat.v2.pinepg.in`) or set to the correct UAT base URL.
5. Test end-to-end with each of the three PRD test cards:
   - HDFC: `401200` prefix, cart ₹18,000
   - ICICI: `512345` prefix, cart ₹18,000
   - Axis Debit: `411111` prefix, cart ₹18,000

**Definition of done:** `/api/config/status` returns `pine_mode: live`, and a `/api/rank-offers` call with a real BIN returns `source: live` with non-empty `ranked_offers`.

---

### 1.2 Fix the `_preferred_tenure` Boundary

**Current state:** `scoring.py` line 18 uses `<= 3_000_000` for the 6-month bracket, meaning a cart of exactly ₹30,000 (3,000,000 paisa) gets 6-month as preferred. The PRD specifies the boundary as `> ₹30,000` → 12 months, meaning ₹30,000 exactly should already prefer 12 months.

**Fix:** Change `if cart_total_paisa <= 3_000_000` to `if cart_total_paisa < 3_000_000`.

---

### 1.3 Replace LLM Stub With Real Claude API Call

**Current state:** `_llm_stub_reasoning` in `scoring.py` is a deterministic Python function. It does not call the Anthropic API. `ANTHROPIC_API_KEY` is in `.env` but never used anywhere in the codebase.

**What needs to happen:**

1. Add `anthropic` to project dependencies.
2. Create a function `_llm_tiebreak(context, top_two)` that calls `claude-sonnet-4-20250514` with a structured prompt containing: card tier, cart value in rupees, and both candidate offers (issuer, tenure, monthly installment, offer type). Request a JSON response with fields `winner_offer_id` (string) and `reasoning` (string, max 200 chars).
3. Replace the call to `_llm_stub_reasoning` in `rank_offers_with_metadata` with `_llm_tiebreak`. Keep the stub as fallback if the API call fails or times out (wrap in try/except, fall back to stub on any error).
4. The LLM invocation must complete within the remaining time budget. Cap the Anthropic call at 3 seconds (separate from the 150ms Pine/BIN budget — the LLM is called after scoring, not in parallel).

**Prompt to use:**

```
System: You are a payment offer ranking assistant for Pine Labs checkout.
Given two near-equal EMI offers, pick the one more likely to convert for this customer.
Reply only with valid JSON: {"winner_offer_id": "<id>", "reasoning": "<max 200 chars>"}

User: Card: {card_tier} {card_type} from {bank_name}. Cart: ₹{cart_rupees}. Merchant: {merchant_category}.
Option A — id: {offer_a_id}, {offer_a_tenure} months, ₹{offer_a_monthly}/mo, {offer_a_type}, score {score_a}.
Option B — id: {offer_b_id}, {offer_b_tenure} months, ₹{offer_b_monthly}/mo, {offer_b_type}, score {score_b}.
```

---

### 1.4 Expand Historical Rates to All Four Merchant Categories

**Current state:** `historical_rates.json` has 8 rows, all `merchant_category: ELECTRONICS`. Other categories return empty historical rates, so the 15-point historical signal is always 0 for JEWELLERY, APPAREL, FURNITURE.

**What needs to happen:** Expand the fixture to cover all four PRD merchant categories for the three demo banks. The values are fabricated priors — use these:

| bin_prefix | bank_name | merchant_category | tenure_in_month | conversion_rate |
|---|---|---|---|---|
| 4012 | HDFC BANK | JEWELLERY | 12 | 0.62 |
| 4012 | HDFC BANK | JEWELLERY | 6 | 0.44 |
| 4012 | HDFC BANK | APPAREL | 3 | 0.38 |
| 4012 | HDFC BANK | APPAREL | 6 | 0.29 |
| 4012 | HDFC BANK | FURNITURE | 12 | 0.58 |
| 4012 | HDFC BANK | FURNITURE | 6 | 0.41 |
| 4000 | HDFC BANK | JEWELLERY | 12 | 0.62 |
| 4000 | HDFC BANK | APPAREL | 3 | 0.38 |
| 4000 | HDFC BANK | FURNITURE | 12 | 0.58 |
| 5123 | ICICI BANK | JEWELLERY | 12 | 0.55 |
| 5123 | ICICI BANK | JEWELLERY | 6 | 0.40 |
| 5123 | ICICI BANK | APPAREL | 3 | 0.33 |
| 5123 | ICICI BANK | FURNITURE | 12 | 0.51 |
| 4375 | ICICI BANK | JEWELLERY | 12 | 0.55 |
| 4375 | ICICI BANK | APPAREL | 3 | 0.33 |
| 4375 | ICICI BANK | FURNITURE | 12 | 0.51 |
| 4111 | AXIS BANK | JEWELLERY | 6 | 0.48 |
| 4111 | AXIS BANK | APPAREL | 3 | 0.31 |
| 4111 | AXIS BANK | FURNITURE | 12 | 0.46 |

**Why:** Switching merchant category in the frontend from ELECTRONICS to JEWELLERY with the same HDFC card should visibly change the top offer from 6-month to 12-month. This only works if JEWELLERY has historical rates that score the 12-month higher.

---

### 1.5 Add a Demo Seed Script

**What needs to happen:** Create `scripts/seed_demo.py` that inserts pre-built session and outcome rows directly into `demo.sqlite3`. This populates the analytics dashboard before the demo starts.

Seed the following:
- 30 sessions with HDFC BANK, ELECTRONICS, various cart values
- 15 of those outcomes as EMI (50%)
- 10 sessions with ICICI BANK, ELECTRONICS
- 5 of those outcomes as EMI (50%)
- 5 sessions with AXIS BANK, ELECTRONICS
- 2 of those as EMI (40%)
- Mix of `llm_invoked = 1` for about 8 sessions, with realistic reasoning strings
- All sessions have `fallback_mode = 0`

Pre-populated reasoning strings to use:
- `"HDFC PREMIUM, ₹45K cart: 12-month selected — ₹3,750/mo sits below psychological ₹4,000 threshold."`
- `"ICICI GOLD, ₹18K cart: No-cost 6-month prioritised — zero interest matches mid-value cart profile."`
- `"HDFC PREMIUM, ₹18K cart: 6-month No-Cost over 3-month despite equal score — lower monthly commitment preferred."`

The script should be idempotent: check if sessions already exist and skip if count > 10.

---

## Section 2: Frontend — What Needs To Be Fixed or Added

### 2.1 Cart Value Preset Buttons

**Current state:** Cart total is an editable text input in paisa (`cart-total` input). Judges will not understand paisa. The value does not re-trigger ranking when changed.

**What needs to happen:**

1. Add three preset buttons above the cart input: **₹7,000**, **₹18,000**, **₹45,000**. Clicking a preset sets `cartTotalPaisa` to the corresponding paisa value (700000, 1800000, 4500000) and immediately re-calls `maybeRankOffers` with `force: true`.
2. Change the cart input label and display from "Cart total (paisa)" to "Cart total (₹)". Show the value in rupees (divide by 100) while storing in paisa internally.
3. When the cart value changes via input, call `maybeRankOffers` with `force: true` after a 400ms debounce. Do not re-call on every keypress.

**Demo effect:** Changing from ₹18,000 to ₹45,000 shifts the top offer from 6-month to 12-month. Changing to ₹7,000 removes the 12-month offer entirely (min amount filter). All visible in real time.

---

### 2.2 Merchant Category Preset Buttons

**Current state:** Merchant category is a free-text input. The dropdown is not constrained to the four valid categories.

**What needs to happen:**

1. Replace the free-text merchant category input with four preset buttons: **Electronics**, **Jewellery**, **Apparel**, **Furniture**.
2. Clicking a preset sets `merchantCategory` to the corresponding enum value and immediately re-calls `maybeRankOffers` with `force: true`.
3. Keep the active category visually highlighted (same pattern as scenario cards).

**Demo effect:** Switching from Electronics to Jewellery with the same HDFC card shifts the top offer from 6-month to 12-month because historical conversion rates favour longer tenures in jewellery. This demonstrates the engine is merchant-context-aware.

---

### 2.3 Before/After Conversion Chart

**Current state:** `AnalyticsPage.tsx` shows benchmark numbers as text metrics. `before_after_benchmark` fields are computed and returned by the backend. Recharts is installed but not imported anywhere.

**What needs to happen:** Add a bar chart using Recharts `BarChart` directly inside the existing "Before vs after" panel in `AnalyticsPage.tsx`. Two bars: "Personalized" (green) using `personalized_emi_rate`, "Default order" (grey) using `default_order_emi_rate`. Label the gap between the bars with the `uplift_rate` value in percentage points.

No new component file is needed. The chart goes inline in the existing `before vs after` section, replacing the current plain text bars.

---

### 2.4 LLM Reasoning Visible in UI

**Current state:** The `llm_reasoning` field is rendered inline above `PopupRenderer` when present. The reasoning panel exists. However with the stub, the reasoning string is generic ("Near-tie resolved in favor of the tenure..."). Once the real LLM is wired (Section 1.3), this panel will show the actual Claude reasoning.

**No code change needed here.** The panel is already rendered. This item is a reminder that the panel depends on Section 1.3 being done — the UI is ready.

---

### 2.5 Fix Default Order Fixture — Make the "Before" State Dramatic

**Current state:** In `hdfc_success.json`, the default order is HDFC first (default_rank 1, 2, 3) and Bajaj at default_rank 4. When the toggle is switched to "Default EMI order", HDFC still appears at the top. The contrast between personalized and default is weak.

**What needs to happen:** Reorder `hdfc_success.json` so Bajaj Finserv has `default_rank: 1` and HDFC offers have `default_rank: 2, 3, 4`. The engine will then move HDFC to rank 1 in personalized mode, while the default view shows Bajaj first — exactly the scenario the PRD demo script describes in Minute 1.

Only the `default_rank` fields need to change. No other fields change.

---

## Section 3: Data

### 3.1 No External Download Required

All data is hardcoded or fabricated. Specific items:

- **BIN table** (`demo_bins.json`): 6 entries currently. No download needed. For the demo the existing 6 BINs (HDFC, ICICI, Axis) are sufficient. The live Pine API provides offer data regardless of BIN table coverage — the BIN table only determines card_info enrichment.
- **Historical rates** (`historical_rates.json`): Expand per Section 1.4 above. All fabricated values.
- **Pine Labs test cards**: Already in the PRD. HDFC `4012007141112`, ICICI `5123456789012346`, Axis `4111111111111111`. Already aligned in `demo_bins.json` and scenario presets.
- **Session seed data**: Created by the seed script in Section 1.5. No external source.

---

## Section 4: AI Architecture — Single API Call, Not Multi-Agent

### Current Architecture

The system makes **one direct Anthropic API call** in a specific, narrow condition: when the top two ranked offers score within 5 points of each other after Stage 2 scoring. This is not a multi-agent framework, not LangGraph, not an agent loop. It is a single synchronous function call that happens inside the scoring pipeline.

**This is the right choice for this product.** Here is why.

The engine's job is to return a ranked offer list in under 200ms. The 150ms budget is consumed by three parallel I/O calls (BIN lookup, Pine API, DB query). The LLM call happens after those resolve, with a separate 3-second cap. A multi-agent framework (LangGraph, CrewAI, etc.) adds orchestration overhead, retry logic, and state management that serves no purpose here — there is only one decision being made, and it is bounded by latency.

The PRD mentions LangGraph in the tech stack table but describes it as: "single-agent, multi-tool, state graph for fallback logic." That means one agent with tool calls — not a pipeline of agents. The current architecture already satisfies this: the scoring engine is the agent, BIN lookup and Pine API are the tools, and the timeout/fallback logic is the state graph.

### What the Single Claude Call Does

```
Input:  card_tier, bank_name, merchant_category, cart_value_rupees,
        offer_A {id, tenure, monthly_installment, offer_type, score},
        offer_B {id, tenure, monthly_installment, offer_type, score}

Output: {winner_offer_id: string, reasoning: string (max 200 chars)}
```

This is the only AI call in the system. Everything else is deterministic Python.

---

## Section 5: Additional APIs and MCP — What to Use and What to Skip

### Pine Labs MCP Server — Use It

**What it is:** Pine Labs provides an MCP server that allows Claude to call payment APIs directly as tools. The PRD lists this under the tech stack.

**Actual use case for the demo:** During the demo, when the judge is watching, the LLM tiebreak call goes through the MCP server instead of the direct Anthropic SDK. This means the judge can see in the Claude trace: "Called Pine Labs tool: get_emi_offers → received 8 issuers → selected HDFC 12-month because monthly installment crosses the ₹4,000 threshold." This is more impressive than a black-box API call.

**How to set it up:** Follow `https://developer.pinelabsonline.com/docs/mcp-server-integration-guide`. The MCP server wraps the same Pine Labs APIs already being called.

**Verdict: Set up the MCP server for the demo trace. Do not redesign the backend around it.**

---

### Anthropic API — Already Decided

Single direct call via Anthropic Python SDK. Model: `claude-sonnet-4-20250514`. No streaming, no tool use, structured JSON output. Cap at 3 seconds. Fall back to stub on timeout or error.

---

### What to Skip

**Exchange rate / currency conversion APIs:** Not needed. All values are in paisa. No multi-currency.

**Credit bureau / CIBIL APIs:** Out of scope. The engine does not assess creditworthiness — it ranks offers the bank already pre-approved.

**Geolocation APIs:** Not worth adding. Device type is sufficient context. Geolocation adds complexity with no demo payoff.

**SMS / WhatsApp notification APIs:** Out of scope for a checkout demo.

**Product catalogue APIs:** The engine receives `product_code` and `product_amount` from the frontend. No external product lookup is needed — what matters to the engine is the total cart value and whether a brand subvention scheme applies, both of which come from the Pine API response.

**Additional LLM providers:** Use only Claude. The PRD specifies it, and introducing a second provider creates fallback complexity with no benefit.

---

## Section 6: Implementation Order

Do these in this order. Each item unblocks the next demo step.

1. Fix `_preferred_tenure` boundary (5 minutes, one line)
2. Expand `historical_rates.json` to all 4 categories (30 minutes, data entry)
3. Fix `hdfc_success.json` default_rank ordering (10 minutes)
4. Add cart value preset buttons with rupee display (45 minutes)
5. Add merchant category preset buttons (30 minutes)
6. Verify and fix live Pine Labs integration (2–4 hours depending on API response shape)
7. Wire real Claude API call for LLM tiebreak (2 hours)
8. Add demo seed script (1 hour)
9. Add Recharts before/after bar chart in AnalyticsPage (1 hour)
10. Set up Pine Labs MCP server for demo trace (1–2 hours, optional but recommended)

# MVP Checklist

This file is the working checklist for the Dynamic Affordability Engine MVP.

It reflects:
- the PRD intent
- the current implementation status in this repo
- the remaining work required to reach a complete hackathon MVP

## Current Snapshot

- Completed: product specs, backend ranking engine, fixture-backed offer flow, checkout demo UI, outcome logging, analytics dashboard, payment catalog, automated tests
- Remaining: verified live Pine Labs UAT authentication, real checkout alignment, richer demo storytelling, and MVP polish

## Review-Driven MVP Blockers

- [x] Implement PRD-required LLM tiebreaker path when the top 2 offers are within 5 points
- [x] Replace the fixture-only Pine client with real Pine Labs EMI / affordability API integration
- [x] Run BIN lookup, Pine fetch, and historical/conversion lookup in parallel with a shared timeout budget
- [x] Add frontend 200ms timeout and safe fallback to default ordering
- [x] Let the user select a specific offer and log that exact choice instead of always logging rank 1
- [x] Add hour-of-day context to the ranking request and backend context model
- [x] Add Axis Bank demo scenario to support the intended demo script
- [x] Add before-vs-after analytics visualization for judge-facing impact

## 1. Product Contract And Test-First Source Of Truth

- [x] Create human-readable checkout ranking spec
- [x] Create human-readable scoring rules spec
- [x] Create human-readable analytics outcomes spec
- [x] Create backend fixture files for Pine Labs response scenarios
- [x] Create backend ranking engine test coverage
- [x] Create backend API test coverage
- [x] Create backend persistence test coverage
- [x] Create frontend interaction test coverage for checkout flow
- [x] Create frontend interaction test coverage for popup rendering
- [x] Create frontend interaction test coverage for analytics and outcome logging

## 2. Backend Core Platform

- [x] Set up FastAPI application shell
- [x] Add `POST /api/rank-offers`
- [x] Add `POST /api/log-outcome`
- [x] Add `GET /api/analytics/summary`
- [x] Add `GET /api/config/status`
- [x] Add local fixture-backed Pine client abstraction
- [x] Add BIN lookup service with demo BIN mappings
- [x] Add ranking context and normalized offer models
- [x] Implement Stage 1 hard filters
- [x] Implement Stage 2 weighted scoring
- [x] Return score breakdown data with ranked offers
- [x] Return top recommendations and full EMI option catalog
- [x] Add safe timeout and fallback response handling
- [x] Add SQLite session storage
- [x] Add SQLite outcome logging
- [x] Prevent duplicate session crashes with safe upsert behavior
- [x] Add `/v1/`-aligned API paths or aliases to match the PRD contract
- [x] Replace fixture-only Pine client with live Pine Labs UAT offer discovery client
- [ ] Add real Pine Labs EMI Calculator v2 client support if required by the merchant setup
- [ ] Add real Pine Labs pre-check / eligibility API support if required by the PRD flow
- [ ] Authenticate successfully against Pine Labs using verified UAT credentials
- [x] Normalize real Pine Labs live responses into the internal offer model
- [x] Add robust live-error handling for auth failures, empty responses, and partial issuer coverage
- [x] Run BIN lookup, Pine Labs fetch, and historical-rate lookup in parallel
- [x] Enforce a shared backend timeout budget for ranking dependencies
- [x] Add `hour_of_day` to the ranking context and request lifecycle
- [x] Add `llm_invoked` to session persistence
- [ ] Add a conversion-rate refresh job or equivalent materialized-view update flow
- [x] Add uniqueness protection on historical-rate seed rows to avoid duplicate inserts on reseed
- [ ] Align stored `bin_prefix` privacy rules between session rows and conversion-rate lookups

## 3. Ranking And Personalization Logic

- [x] Rank EMI offers by issuer match, offer type, tenure fit, and historical rate
- [x] Handle unknown BINs without failing the flow
- [x] Handle debit-card filtering rules
- [x] Handle minimum amount eligibility filtering
- [x] Keep deterministic sorting when LLM tie-break is off
- [x] Preserve Pine Labs default rank for comparison
- [x] Implement PRD-required LLM tiebreaker invocation for near-tie offers
- [x] Persist `llm_reasoning` and `llm_invoked` consistently when the tie-break path is used
- [x] Replace the deterministic LLM stub with a real OpenAI tie-break call plus safe fallback
- [x] Add a safe stub or mock reasoning path so analytics can demonstrate the LLM branch before live LLM wiring
- [x] Fix the preferred-tenure boundary so `> Rs 30,000` maps to 12 months exactly as the PRD specifies
- [ ] Validate ranking behavior against real Pine Labs UAT responses
- [ ] Expand fixture and historical datasets to cover more issuer banks on Visa and Mastercard
- [ ] Decide whether BNPL or non-EMI affordability options should enter ranking for the MVP

## 4. Frontend Demo Experience

- [x] Build standalone React checkout demo shell
- [x] Add scenario selection cards
- [x] Support Pine Labs sandbox Visa and Mastercard test card presets
- [x] Trigger ranking when BIN reaches 6 digits
- [x] Allow manual re-analysis of the selected card
- [x] Show loading, error, and fallback states
- [x] Show top recommendations separately from the full EMI list
- [x] Show the full EMI list with reasons for filtered-out options
- [x] Show personalized order vs Pine Labs default order toggle
- [x] Show outcome actions for EMI, full payment, and abandoned flow
- [x] Improve basic visual clarity and step-by-step user flow
- [x] Add an Axis Bank demo scenario card
- [x] Add merchant and merchant-category controls instead of hardcoded `demo-electronics-001 / ELECTRONICS`
- [x] Add cart and product controls tied to the outgoing request payload
- [x] Let the customer choose a specific recommended or full-list offer before logging outcome
- [x] Add a frontend request timeout using `AbortController` and default-order fallback at 200ms
- [ ] Make the demo feel like a true checkout journey rather than a recommendation viewer
- [x] Add clearer inline explanation of why a recommendation moved up or down

## 5. Payment Method And Offer Catalog

- [x] Create a JSON catalog of available payment methods and offer families
- [x] Surface EMI and non-EMI payment method families in the UI
- [x] Include Pine Labs test card references for demo usage
- [ ] Replace static catalog assumptions with live or config-driven Pine Labs method availability where possible
- [ ] Decide which non-EMI methods are only informational and which should participate in the MVP flow

## 6. Analytics And Feedback Loop

- [x] Store sessions locally
- [x] Store user outcomes locally
- [x] Show total sessions
- [x] Show EMI conversion rate
- [x] Show fallback rate
- [x] Show top converting offer
- [x] Show recent sessions
- [x] Refresh analytics after new outcomes are logged
- [x] Add `avg_score_rank1` to analytics output
- [x] Add `llm_invocation_rate` to analytics output
- [x] Add `period_days` to analytics output
- [x] Add before-vs-after benchmark analytics comparing default order against personalized order
- [x] Add before-vs-after conversion chart using Recharts
- [ ] Add more useful reasoning history and session drill-down for demo storytelling
- [x] Ensure "Sample reasoning" renders meaningful values in practice
- [x] Add seeded or replayable benchmark data for stronger demo comparisons

## 7. Pine Labs Integration Work

- [x] Read Pine-related environment variables from `.env`
- [x] Expose current Pine mode and env in the UI
- [x] Align demo presets with Pine Labs sandbox test cards
- [ ] Confirm the correct Pine Labs credential model for this merchant setup
- [ ] Verify the merchant is enabled for the required affordability APIs in UAT
- [x] Implement token generation or the correct Pine auth flow
- [x] Call the live UAT affordability / offer discovery endpoint
- [x] Map live schemes, issuers, tenures, and offer types into the internal ranking format
- [ ] Verify real HDFC, ICICI, Axis, and generic Visa/Mastercard test-card behavior end to end
- [x] Keep fixture fallback available so the demo still works if UAT is unstable

## 8. Checkout And Payment Flow

- [x] Simulate the recommendation step before payment selection
- [ ] Embed the engine into a Pine Labs checkout flow or a close equivalent
- [ ] Decide whether the MVP stops at recommendation selection or continues into payment submission
- [ ] If payment submission is included, implement the minimum viable Pine Labs payment handoff
- [ ] Capture post-selection checkout states in a way that matches the PRD flow more closely

## 9. Demo Readiness

- [x] Provide local run documentation
- [x] Provide test commands
- [x] Keep the demo runnable without live credentials
- [x] Keep the demo resilient when the backend falls back
- [ ] Add a demo path that clearly shows issuer switching across HDFC, ICICI, and Axis
- [ ] Add a clean demo script covering the happy path and fallback path
- [x] Add one-click or simple-command reset for demo data between runs
- [x] Add a single-command local dev runner for frontend and backend together

## 10. Test Coverage Gaps

- [x] Add backend test coverage for the ICICI `437551` ranking case from the PRD
- [x] Add backend analytics endpoint test coverage using seeded data
- [x] Add frontend test coverage for `PaymentOptionsPanel`
- [x] Add stronger frontend test coverage for `AnalyticsPage`
- [x] Add tests for actual selected-offer outcome logging
- [x] Add tests for frontend timeout and fallback behavior
- [x] Add tests for `llm_invoked` behavior, including the disabled path

## 11. Nice To Have But Not Required For MVP

- [ ] Postgres instead of SQLite
- [ ] Hosted deployment
- [ ] Authentication and access control
- [ ] Monitoring and structured production logging
- [ ] Admin tooling for managing weights or issuer rules

## MVP Exit Criteria

The MVP should be considered complete when all of the following are true:

- [x] The demo can run locally without live credentials
- [x] The system can rank and explain EMI recommendations from fixtures
- [x] The UI can show top recommendations and the full EMI list
- [x] The app can log outcomes and update analytics locally
- [ ] The PRD-critical gaps from the latest review are resolved
- [ ] The backend can fetch and rank real Pine Labs UAT offers
- [x] The frontend falls back safely when ranking exceeds 200ms
- [x] The user can select and log an actual chosen offer
- [x] The LLM tie-break path is implemented or convincingly stubbed for demo purposes
- [ ] The demo flow feels like a real checkout personalization journey
- [ ] The sandbox test-card journey is verified end to end with real UAT responses

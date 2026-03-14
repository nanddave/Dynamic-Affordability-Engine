# Checkout Ranking Test Cases

This document is the product contract for checkout personalization behavior.

## Shared Defaults

- Merchant category: `ELECTRONICS`
- Merchant ID: `demo-electronics-001`
- Device type: `DESKTOP`
- Top offers shown: `5`
- Unless a case says otherwise, product details contain:
  - `LAPTOP-123` for `1800000` paise

## TC-RANK-001: HDFC Credit, Mid-Value Electronics Cart

- Input:
  - BIN: `400000`
  - Card type: `CREDIT`
  - Card tier: `PREMIUM`
  - Cart total: `1800000` paise
- Expected top offer:
  - Issuer: `HDFC BANK`
  - Tenure: `6`
  - Offer type: `NO_COST`
- Expected suppressed offers:
  - Offers from unrelated issuers after Stage 1 bank filtering
- Notes:
  - Historical rates may break ties, but the winning offer must stay HDFC 6-month no-cost EMI.

## TC-RANK-002: ICICI Credit, Same Cart

- Input:
  - BIN: `437551`
  - Card type: `CREDIT`
  - Card tier: `GOLD`
  - Cart total: `1800000` paise
- Expected top offer:
  - Issuer: `ICICI BANK`
  - Tenure: `6`
- Expected suppressed offers:
  - HDFC-only offers when the issuer does not match the resolved BIN bank

## TC-RANK-003: Axis Debit, Debit-Ineligible Offers Present

- Input:
  - BIN: `411111`
  - Card type: `DEBIT`
  - Card tier: `CLASSIC`
  - Cart total: `1800000` paise
- Expected behavior:
  - Only offers where `is_debit_emi_issuer = true` remain after Stage 1
  - The top-ranked offer is from `AXIS BANK`

## TC-RANK-004: Unknown BIN

- Input:
  - BIN: `999999`
  - Card type: `UNKNOWN`
  - Card tier: `UNKNOWN`
  - Cart total: `1800000` paise
- Expected behavior:
  - No Stage 1 bank filtering
  - Ranking uses only non-bank signals and historical priors where available
  - Result still returns ranked offers rather than an error

## TC-RANK-005: Below Minimum Eligible Amount

- Input:
  - BIN: `400000`
  - Cart total: `700000` paise
- Expected behavior:
  - Any offer whose `min_amount_paisa` exceeds `700000` is removed before scoring
  - Remaining HDFC offer with 3-month no-cost EMI ranks first

## TC-RANK-006: Near Tie With LLM Disabled

- Input:
  - BIN: `400000`
  - Cart total: `1800000` paise
  - Two HDFC offers score within `5` points
- Expected behavior:
  - No external LLM call
  - Deterministic sort uses score descending, then monthly installment ascending, then issuer and tenure as stable tiebreakers

## TC-API-002: Timeout Fallback

- Trigger:
  - Pine Labs client exceeds timeout budget
- Expected behavior:
  - API returns `fallback = true`
  - Response `source = "fixture"`
  - Ranked offers remain renderable

## TC-FE-003: Delayed Backend Response

- Trigger:
  - Backend returns `fallback = true`
- Expected UI behavior:
  - Popup renders with fallback banner
  - The customer still sees an offer list without waiting indefinitely

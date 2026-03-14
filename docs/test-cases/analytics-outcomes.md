# Analytics and Outcome Test Cases

This document defines session logging and dashboard calculations.

## Outcome Logging

### TC-OUT-001: EMI Selection

- Input:
  - `payment_method_used = EMI`
  - `offer_selected_rank = 1`
  - `offer_selected_issuer = HDFC BANK`
  - `offer_selected_tenure = 6`
- Expected:
  - Outcome row is stored
  - Session remains queryable from analytics

### TC-OUT-002: Full Payment

- Input:
  - `payment_method_used = FULL`
  - offer fields are `null`
- Expected:
  - Outcome row is stored
  - Analytics counts the session but not as an EMI conversion

### TC-OUT-003: Abandoned

- Input:
  - `payment_method_used = ABANDONED`
  - offer fields are `null`
- Expected:
  - Outcome row is stored
  - Analytics counts it as a non-conversion

## Dashboard Metrics

### TC-ANL-001: Summary

Given seeded sessions and outcomes:

- `total_sessions` equals the number of session rows
- `emi_conversion_rate = emi_outcomes / total_sessions`
- `top_converting_offer` uses the offer with the highest EMI selection count
- `fallback_rate = fallback_sessions / total_sessions`
- `sample_reasonings` includes only non-empty reasoning strings

## Failure Tolerance

- Outcome write failure must not bubble to the frontend as an error
- Analytics endpoints must return zero-safe defaults when there is no data

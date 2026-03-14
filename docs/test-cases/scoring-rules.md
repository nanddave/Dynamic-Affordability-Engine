# Scoring Rules Test Cases

This document defines the ranking logic that backend tests and API responses must follow.

## Stage 1 Hard Filters

Offers are removed before scoring when any of the following is true:

| Rule | Condition | Expected Behavior |
| --- | --- | --- |
| Bank match | Resolved `bank_name` is known and does not match `issuer_name` | Remove offer |
| Debit EMI support | `card_type = DEBIT` and `is_debit_emi_issuer = false` | Remove offer |
| Minimum amount | `min_amount_paisa > cart_total_paisa` | Remove offer |
| Unknown BIN | Resolved bank is `UNKNOWN` | Skip bank filter |

## Stage 2 Weights

| Signal | Weight | Rule |
| --- | --- | --- |
| BIN bank match | 35 | Matching issuer gets `35`, unknown BIN gets `0` |
| No-cost EMI | 25 | `NO_COST = 25`, `LOW_COST = 12`, `STANDARD = 0` |
| Tenure fit | 20 | Cart `< 1000000`: 3 months, `1000000-3000000`: 6 months, `> 3000000`: 12 months |
| Historical conversion | 15 | `conversion_rate * 15`, capped at `15` |
| Premium card bonus | 5 | Premium tiers get `5` for brand-supported schemes |

## Score Breakdown Examples

### Example A: HDFC 6-Month No-Cost Offer, Rs 18,000 Cart

- `bank_match`: `35`
- `offer_type`: `25`
- `tenure_fit`: `20`
- `historical_rate`: `10.5`
- `premium_bonus`: `5`
- Expected total: `95.5`

### Example B: Standard 12-Month Offer, Same Cart

- `bank_match`: `35`
- `offer_type`: `0`
- `tenure_fit`: `0`
- `historical_rate`: `7.5`
- `premium_bonus`: `0`
- Expected total: `42.5`

## Sorting Behavior

- Primary sort: `score` descending
- Secondary sort: `monthly_installment` ascending
- Tertiary sort: `issuer_name` ascending
- Final tiebreak: `tenure_in_month` ascending

## LLM Tie-Breaker

- The hook exists but is disabled in v1
- Tests must assert that no external tie-break request is sent when the feature flag is off

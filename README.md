# Dynamic Affordability Engine

Hackathon demo for Pine Labs EMI offer personalization.

## What Works Today

- Env-aware Pine Labs offer discovery client that prefers live UAT/PROD mode when credentials are present and falls back safely to fixtures
- Fixture-backed Pine Labs offer discovery for HDFC, ICICI, Axis, unknown BIN, empty results, and timeout fallback
- FastAPI ranking and analytics endpoints
- React demo checkout with personalized vs default ordering
- Outcome logging from the UI
- Analytics summary that updates as demo sessions are logged
- Recharts before-vs-after conversion chart for the judge-facing benchmark view
- Real OpenAI tie-break call with safe local fallback when the OpenAI API is unavailable
- Demo presets aligned to Pine Labs official EMI sandbox cards for HDFC and ICICI

## Local Run

### One Command

```bash
./scripts/dev.sh
```

### Backend

```bash
./.venv/bin/uvicorn backend.run_demo:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm run dev
```

The frontend runs on `http://localhost:5173` and proxies API requests to the backend on `http://localhost:8000`.

## Demo Reset

```bash
./scripts/reset_demo_data.sh
```

This removes the local `demo.sqlite3` file so the next backend start reseeds demo history from fixtures.

## Demo Seed

```bash
./.venv/bin/python scripts/seed_demo.py
```

This adds replayable session and outcome data to `demo.sqlite3` so the analytics dashboard starts with realistic benchmark and reasoning history. The seed script is idempotent and skips reseeding once demo data already exists.

## Test Commands

```bash
./.venv/bin/pytest
cd frontend && npm test
cd frontend && npm run build
```

## Credentials

Place Pine Labs UAT credentials in `.env`. When `PINE_ENV`, `PINE_CLIENT_ID`, `PINE_CLIENT_SECRET`, and `PINE_MERCHANT_ID` are all present, the backend switches to live mode automatically and still falls back to fixtures if UAT errors or times out. Add `OPENAI_API_KEY` to enable the near-tie LLM tiebreak path; without it the backend uses the local deterministic stub.

Optional overrides:

```bash
PINE_TIMEOUT_MS=1200
PINE_BASE_URL=https://pluraluat.v2.pinepg.in
PINE_AUTH_URL=https://pluraluat.v2.pinepg.in/api/auth/v1/token
PINE_DISCOVERY_URL=https://pluraluat.v2.pinepg.in/api/affordability/v1/offer/discovery
OPENAI_TIEBREAK_MODEL=gpt-4.1-mini
```

## Live Smoke Check

```bash
./.venv/bin/python scripts/smoke_live_rank.py
```

This runs a lightweight end-to-end API smoke against `/api/config/status` and three `/api/rank-offers` scenarios (HDFC, ICICI, Axis) using the current `.env`. It exits successfully only when at least one scenario returns non-fallback live Pine offers.

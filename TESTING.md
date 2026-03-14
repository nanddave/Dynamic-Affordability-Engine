# Testing Guide

## Backend

Run:

```bash
./.venv/bin/pytest
```

Focus areas:

- ranking rules
- Pine fixture normalization
- API behavior and fallbacks
- session/outcome persistence

## Frontend

Run:

```bash
cd frontend
npm test
```

Focus areas:

- BIN capture at 6 digits
- popup rendering and fallback state
- before/after comparison
- analytics rendering

## Production Check

Run:

```bash
cd frontend
npm run build
```

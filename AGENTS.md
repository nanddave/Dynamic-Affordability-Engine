# Repo Working Notes

## Project Shape

- Backend: FastAPI app in `backend/app`
- Frontend: React + Vite demo in `frontend`
- Product source of truth: `docs/test-cases`

## Working Defaults

- Keep the app runnable in fixture mode even when Pine Labs credentials are incomplete.
- Treat the Markdown specs in `docs/test-cases` as the behavioral contract.
- Add tests before changing ranking or checkout behavior.

## Validation

- Backend tests: `./.venv/bin/pytest`
- Frontend tests: `cd frontend && npm test`
- Frontend build: `cd frontend && npm run build`

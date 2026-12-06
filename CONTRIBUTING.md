# Contributing to Campanio

## Folder Layout

- `backend/` — Flask + SQLAlchemy 2.x + Alembic + SQLite API server.
- `frontend/` — Vite + vanilla ES module frontend (`src/`), built into `backend/static/`.

## Coding & Security Guidelines

- **API client**: `frontend/src/services/api.js` is the only file allowed to call `fetch`.
- **XSS prevention**: Escape all user-supplied text with `esc()` from `frontend/src/lib/escape.js`. Never use inline event handlers (`onclick=...`).
- **Validation**: Mirror limits in the UI, but enforce all rules on the server (`backend/app/security.py`, `backend/app/schemas.py`).
- **No secrets**: Never commit `.env`, SQLite `.db` files, plaintext passwords, or demo credentials.

## Checks Before Committing

```bash
# Backend tests
cd backend && pytest -v

# Frontend lint, unit tests, and production build
cd frontend && npm run lint && npm test && npm run build
```

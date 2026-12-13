# TableTurn — Multi-restaurant Management SaaS

Next.js 16 (App Router, TS, Tailwind v4, TanStack Query, RHF + Zod) · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL.

```
backend/        FastAPI API (app/core, models, schemas, services, api/v1, dependencies), migrations/, tests/
frontend/       Next.js app: (marketing) (auth) (owner) (admin) print/bill/[billId]
documentation/  requirements, database-schema, api-documentation, user-workflow, deployment
```

## Run locally (Windows / macOS / Linux)
Backend (uses SQLite by default so you need no database to try it; set `DATABASE_URL` for PostgreSQL):
```bash
cd backend
python -m venv .venv && .venv/Scripts/activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                                   # edit secrets; remove the DATABASE_URL line to use SQLite
alembic upgrade head
python -m app.scripts.seed_plans
ADMIN_PASSWORD='<choose-a-strong-password>' python -m app.scripts.create_admin --email admin@yourdomain.com
uvicorn app.main:app --reload --port 8000              # docs at http://localhost:8000/docs
```
Frontend:
```bash
cd frontend
cp .env.local.example .env.local                       # NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm install && npm run dev                              # http://localhost:3000  (admin: /admin/login)
```

## Tests
```bash
cd backend && pytest -q          # 68 tests: auth, tenant isolation, menu, tables, orders, billing math, idempotency, reports, subscriptions
cd frontend && npm run build     # type-checks + builds all 26 routes
```

## Status — what is verified and what is not
Verified: backend test suite (SQLite); Alembic upgrade on SQLite and PostgreSQL DDL generation (offline); production frontend build; manual browser run of register → login → order → GST bill → finalize → receipt page, and admin login + dashboard.
**Not yet verified (you must do these):** running against a real PostgreSQL (row locks / partial unique index are exercised only on SQLite here), a physical 80mm thermal printer, multi-browser print dialogs, mobile devices, real ImageKit uploads (needs your keys), email for password reset (no provider wired), load testing. See `documentation/deployment.md`.
Not built: Postgres Row-Level Security (API-level isolation + tests instead), frontend automated tests, staff roles.

See `documentation/deployment.md` for deployment and the go-live checklist.

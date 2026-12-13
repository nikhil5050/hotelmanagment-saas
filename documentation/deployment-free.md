# Free deployment (no cost, no customers yet)

Stack: **Neon** (PostgreSQL) + **Render** (FastAPI) + **Vercel** (Next.js). The frontend forwards `/api/v1/*` to the backend, so everything appears under one URL: `https://<project>.vercel.app` (admin panel: `/admin/login`). No domain needed.

## 1. Database — Neon (neon.tech, free plan)
1. Sign up → create a project (region closest to your users, e.g. Singapore/Mumbai if offered).
2. Copy the **connection string** (looks like `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require`). This is `DATABASE_URL`.
3. (Recommended) Create a second **branch** called `test` and copy its string as `TEST_DATABASE_URL`.

## 2. Verify on real PostgreSQL (once, from your PC)
```bash
cd backend
set TEST_DATABASE_URL=<the test branch string>        # PowerShell: $env:TEST_DATABASE_URL="..."
pytest -q                                              # runs all tests on PostgreSQL (drops/recreates tables in the TEST branch only!)
set DATABASE_URL=<main string> && alembic upgrade head # creates the real tables
```
If anything fails on Postgres, send me the output.

## 3. Backend — Render (render.com, free Web Service)
New → Web Service → connect GitHub repo → Root Directory `backend`.
- Runtime: Python 3 · Build: `pip install -r requirements.txt`
- Start: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
- Instance type: **Free**
- Environment variables: `PYTHON_VERSION=3.12.6`, `APP_ENV=production`, `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY` (two different random values: `python -c "import secrets;print(secrets.token_urlsafe(48))"`), `FRONTEND_URL=https://<project>.vercel.app` (fill after step 4), `ADMIN_FRONTEND_URL` (same), `SMTP_*`, `PAYMENT_UPI_ID`, `PAYMENT_BANK_DETAILS`, `ADMIN_CONTACT`, `TRIAL_DAYS=14`. Leave `COOKIE_DOMAIN` empty.
- Health check path: `/health`.
- Free instances **sleep after ~15 min idle** (first request then takes ~30–60 s). Fix for free: create an UptimeRobot (free) HTTP monitor on `https://<your-api>.onrender.com/health` every 5 minutes.
- Then open Render → Shell (or run locally with the Neon URL):
  `ADMIN_PASSWORD='...' python -m app.scripts.create_admin --email you@gmail.com` and `python -m app.scripts.seed_plans`.

## 4. Frontend — Vercel (vercel.com, Hobby plan)
Import repo → Root Directory `frontend` → env vars:
- `NEXT_PUBLIC_API_URL=/api/v1`
- `BACKEND_URL=https://<your-api>.onrender.com`
Deploy, copy the `.vercel.app` URL into Render's `FRONTEND_URL`/`ADMIN_FRONTEND_URL`, redeploy Render.

## 5. Smoke test
Register → dashboard → add category/product/table → order → bill → print → sign out → sign in → **reload the page and confirm you stay logged in** → `/admin/login` → forgot-password email.

## Limits to know
- Vercel Hobby is for **non-commercial** use. Once you charge customers, move to Vercel Pro or Netlify/Cloudflare Pages (same build) — budget for it with the first payment.
- Render free: sleeps when idle (use the pinger); Neon free: ~0.5 GB, DB wakes in ~1 s after idle; **no automatic backups you can rely on** → run `pg_dump` weekly to your PC.
- ImageKit and Sentry have free tiers; both are optional until you have users.
- Free plans change; check each site's current pricing page before relying on them.
- When customers pay: upgrade Render (always-on), then optionally add a custom domain + Railway/Neon paid, and re-read `deployment.md`.

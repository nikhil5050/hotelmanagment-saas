# Deployment guide (Vercel + Railway + ImageKit + Sentry)

Replace `yourproduct.in` with your real domain throughout.

## 0. Before you start
1. Buy a domain (any registrar). You will create 4 hostnames: `yourproduct.in`, `app.`, `admin.`, `api.`
2. Create free accounts: GitHub, Vercel, Railway, ImageKit, Sentry.
3. Push the code to a **private** GitHub repo (`restaurant-saas/` as the repo root).

## 1. Railway — database + API
1. Railway → New Project → **Provision PostgreSQL**.
2. In the same project → **New → GitHub Repo** → pick your repo → Settings → **Root Directory = `backend`**.
3. Variables (Service → Variables). Generate secrets with `python -c "import secrets;print(secrets.token_urlsafe(48))"` (use a *different* value for each secret):

| Variable | Value |
|---|---|
| `APP_ENV` | `production` (the app refuses to start with default secrets or SQLite) |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (Railway reference variable) |
| `JWT_SECRET_KEY` | random 48+ chars |
| `JWT_REFRESH_SECRET_KEY` | different random 48+ chars |
| `FRONTEND_URL` | `https://app.yourproduct.in` |
| `ADMIN_FRONTEND_URL` | `https://admin.yourproduct.in` |
| `EXTRA_CORS_ORIGINS` | `https://yourproduct.in` (optional) |
| `COOKIE_DOMAIN` | `.yourproduct.in` (so login cookies work between `app.`/`admin.` and `api.`) |
| `IMAGEKIT_PUBLIC_KEY` / `IMAGEKIT_PRIVATE_KEY` / `IMAGEKIT_URL_ENDPOINT` | from ImageKit dashboard → Developer options |
| `SENTRY_DSN` | from Sentry (Python/FastAPI project) |
| `TRIAL_DAYS` | `14` (or `0` = no access until you activate manually) |
| `PAYMENT_UPI_ID`, `PAYMENT_BANK_DETAILS`, `ADMIN_CONTACT` | shown on the owners' Subscription page |

4. Deploy. `railway.json`/`Procfile` runs `alembic upgrade head` (creates all tables) then starts the API. Health check: `/health`.
5. Settings → Networking → **Custom Domain** `api.yourproduct.in` → add the CNAME Railway shows at your DNS provider. HTTPS is automatic.
6. Create your Super Admin and default plans (Railway → service → **Shell**, or `railway run`):
   ```
   ADMIN_PASSWORD='<strong password>' python -m app.scripts.create_admin --email you@yourdomain.com --name "Your Name"
   python -m app.scripts.seed_plans
   ```
   Use a real email domain (reserved ones like `.test`/`.local` are rejected by validation).

## 2. Vercel — one Next.js app, three hostnames
The frontend is a single Next.js project; `proxy.ts` routes `admin.*` to the admin pages.
1. Vercel → Add New Project → import the repo → **Root Directory = `frontend`** (framework auto-detected).
2. Environment variable: `NEXT_PUBLIC_API_URL = https://api.yourproduct.in/api/v1` (this is the *only* variable; never put secrets in `NEXT_PUBLIC_*`).
3. Deploy, then Settings → Domains → add `yourproduct.in`, `app.yourproduct.in`, `admin.yourproduct.in`; add the DNS records Vercel lists.
4. Test: `https://app.yourproduct.in` (redirects to dashboard/login), `https://admin.yourproduct.in/login`.

> **Why custom domains matter:** the refresh-token cookie is `SameSite=Lax`. It only works when the site and API share a registrable domain (`*.yourproduct.in`). Do not test production on `*.vercel.app` + `*.up.railway.app` — login will not persist across reloads.

## 3. ImageKit
Create an account → Developer options → copy Public key, Private key, URL endpoint into Railway. Uploads go browser → ImageKit using a signature from `/api/v1/uploads/imagekit-auth`; the backend only accepts image URLs under your endpoint.

## 4. Sentry
Add the DSN to Railway (`SENTRY_DSN`). `send_default_pii` is off. For the frontend you can add `@sentry/nextjs` later (use a *public* DSN).

## 5. Backups (do this before onboarding real customers)
- Railway Postgres → **Backups** → enable scheduled backups.
- Also keep your own weekly dump: `pg_dump "$DATABASE_URL" -Fc -f backup.dump`.
- **Test a restore** into a scratch database: `createdb restore_test && pg_restore -d restore_test backup.dump`, then point a staging API at it and check a bill. An untested backup is not a backup.

## 6. Go-live checklist
- [ ] `APP_ENV=production`, both JWT secrets unique & random
- [ ] CORS origins are only your real domains
- [ ] Super Admin created; default plans edited with real prices
- [ ] Register a test restaurant → take an order → bill → print on **your real 80mm printer**
- [ ] Expire a test subscription (Admin → extend to a past date is not possible; use a 0-day plan or wait) and confirm orders/billing are blocked but history/export work
- [ ] Backup + restore tested
- [ ] Sentry receives a test error
- [ ] Update marketing-page prices; add Terms/Privacy pages (legal — get advice)

## 7. Operating notes
- **Password-reset emails:** no email provider is wired in the MVP; in non-production the reset link is logged. Before launch add Resend/SES/SMTP in `auth.forgot_password`.
- **Rate limiting** is in-process (one instance). If you scale to >1 instance, move `app/utils/ratelimit.py` to Redis.
- **Migrations:** after changing models run `alembic revision --autogenerate -m "msg"`, review the file, commit; Railway applies it on the next deploy.
- **Row-Level Security:** not enabled in this MVP. Isolation is enforced in the API (every query is scoped by the restaurant derived from the user's membership) and covered by tests. RLS is a worthwhile extra layer for a later hardening phase.

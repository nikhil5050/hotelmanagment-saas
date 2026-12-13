# API (base path `/api/v1`)

Interactive docs while developing: `http://localhost:8000/docs` (disabled when `APP_ENV=production`).

Auth: `Authorization: Bearer <access token>`. Refresh token is an httpOnly cookie (`rt_owner` at `/api/v1/auth`, `rt_admin` at `/api/v1/admin/auth`). Errors: `{ "detail": "...", "code": "..." }`; validation errors (422): `{ "detail": "Validation failed", "errors": [{field, message}] }`. Money is returned as strings (`"168.00"`). Lists: `{items,total,page,page_size}`.

## Owner
- **Auth**: `POST /auth/register|login|refresh|logout|forgot-password|reset-password|change-password`, `GET|PUT /auth/me`
- **Restaurant**: `GET|PUT /restaurant`, `GET|PUT /restaurant/settings`, `GET /uploads/imagekit-auth`
- **Menu**: `GET|POST /categories`, `PUT|DELETE /categories/{id}`; `GET|POST /products`, `GET|PUT|DELETE /products/{id}`, `PATCH /products/{id}/availability` (filters: `q`, `category_id`, `available_only`)
- **Tables**: `GET|POST /tables`, `PUT|DELETE /tables/{id}`, `GET /tables/{id}/current-order`
- **Orders** (writes need an active subscription): `GET|POST /orders`, `GET /orders/{id}`, `POST /orders/{id}/items`, `PATCH|DELETE /orders/{id}/items/{item_id}`, `PATCH /orders/{id}/status` (cancel only), `POST /orders/{id}/request-bill`
- **Billing**: `POST /bills/preview`, `POST /bills/finalize` (needs `idempotency_key`; retry returns the same bill with 200), `GET /bills` (`q,from,to,payment_method,status,sort,page`), `GET /bills/{id}`, `GET /bills/{id}/print`, `POST /bills/{id}/void` (`{reason}`)
- **Reports**: `GET /reports/dashboard?preset=today|yesterday|last_7_days|last_30_days|this_month|custom&from&to`, `/reports/daily?date=`, `/weekly?date=`, `/monthly?month=YYYY-MM`, `/custom?from&to`, `/payment-methods`, `/top-products`, `/export.csv?from&to`
- **Subscription/Support**: `GET /subscription`, `GET|POST /support`

## Super Admin (`/admin`, admin token only)
`POST /auth/login|refresh|logout`, `GET /me`, `GET /dashboard`, `GET|POST /restaurants`, `GET /restaurants/{id}`, `PATCH /restaurants/{id}/status`, `GET|POST /plans`, `PUT /plans/{id}`, `GET|POST /subscriptions`, `POST /subscriptions/{id}/renew`, `POST /subscriptions/{id}/action` (`suspend|cancel|reactivate|extend`), `GET|POST /subscription-payments`, `POST /subscription-payments/{id}/verify`, `GET /support`, `PATCH /support/{id}`, `GET /audit-logs`.

Status codes worth knowing: `401` not signed in · `402` subscription inactive · `403` wrong role/audience · `404` also returned for other tenants' ids · `409` conflict (duplicate table, occupied table, already billed) · `429` rate limited.

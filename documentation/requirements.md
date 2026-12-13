# Requirements, assumptions & business rules

Product: multi-restaurant Restaurant Management SaaS (owner panel, super-admin panel, marketing site). No payment gateway, no online ordering, no staff logins, no offline mode (MVP).

## Assumptions made (the prompt left these open)
1. **Roles.** One role exists in the MVP: `owner` per restaurant (+ platform `super admin`). Users have exactly one restaurant membership.
2. **Trial policy.** New restaurants get `TRIAL_DAYS` (default 14) of full access. `TRIAL_DAYS=0` means no access until the admin activates a plan.
3. **Expiry policy.** When a subscription is expired / suspended / cancelled, or the restaurant is suspended by admin:
   - BLOCKED (HTTP 402): create order, add/change/remove items, request bill, cancel order, finalize bill.
   - ALLOWED: login, view menu/tables/orders/bills, reprint, reports, CSV export, void bill, edit menu/settings, subscription page, support requests.
4. **Expiry is computed on read** (`trial/active` + expiry date in the past ⇒ `expired`); no cron needed for correctness.
5. **One subscription row per restaurant.** History is in `subscription_payments` + `audit_logs`.
6. **Renewal** adds the plan duration to the *current* expiry if still running (no lost days), otherwise to today.
7. **MRR** (admin dashboard) = sum over *active* subscriptions of the plan's monthly price (or yearly price ÷ 12). It is configured value, not collected cash.
8. **Void policy.** A voided bill stays forever (marked VOID, reprintable) and is **excluded from all sales/GST/payment totals**; reports show a separate `voided_count/voided_total`. The order stays `completed` and the table is not re-opened.
9. **Report day** = the bill's creation time in the restaurant's timezone (default `Asia/Kolkata`). Week = Monday–Sunday.
10. **Order items.** Removing an item marks it `is_cancelled` (kept for audit) and cannot remove the last item (cancel the order instead). Identical product+price+note lines merge quantities. Adding items to a `bill_pending` order returns it to `running`.
11. **Order cancel** is allowed only before billing; `completed` can only be reached by finalizing a bill.
12. **Bill / order numbers** are sequential per restaurant (gap-free counters incremented under a row lock).

## Billing & GST rules (all computed on the server — `app/services/billing_calc.py`)
- Line = qty × unit price (price snapshotted when the item was added).
- Discount (amount or %) applies before tax, is spread pro-rata across lines, last line absorbs rounding. Validation: ≥0, ≤ subtotal, ≤ restaurant's max-discount %.
- GST off ⇒ no tax. GST on: product GST rate if set, else restaurant default.
  - Exclusive: tax = taxable × rate. Inclusive: taxable = net ÷ (1+rate).
  - Tax split: CGST+SGST (equal halves; SGST takes the odd paisa) or IGST if the restaurant is set to inter-state.
- `grand_total = Σ taxable + Σ tax`, rounded half-up to 2 dp per line.
- **Not handled (validate with an accountant before production):** composition scheme, service charge, per-item tax-slab mixes in a single invoice-level rounding rule, HSN codes, place-of-supply switching per bill, e-invoicing. Tax settings are configurable per restaurant; nothing here is tax advice.
- Finalization is **idempotent** on `(restaurant, idempotency_key)`; additionally `bills.order_id` is unique and the order row is locked, so double-clicks, retries, and concurrent requests produce exactly one bill.

## Security summary
bcrypt password hashing · JWT access tokens (15 min, in memory only) · rotating refresh tokens in httpOnly cookies, hashed in DB, reuse ⇒ whole family revoked · separate `owner`/`admin` token audiences · tenant derived from membership (client-sent restaurant ids ignored) · cross-tenant ids return 404 · login/register/reset rate limits · CORS allow-list · security headers · image URLs restricted to your ImageKit endpoint · CSV formula-injection neutralised · audit log for sensitive actions · generic 500s (details go to logs/Sentry).

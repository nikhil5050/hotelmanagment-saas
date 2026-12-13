# Database schema (PostgreSQL, SQLAlchemy 2.0, Alembic)

All PKs are UUID. Money = `NUMERIC(12,2)`. Timestamps are UTC (`timestamptz`); local time is derived from `restaurant_settings.timezone`.
Source of truth: `backend/app/models/models.py` · migration: `backend/migrations/versions/0001_initial_schema.py`.

| Table | Purpose / key constraints |
|---|---|
| users | email (unique, lowercase), bcrypt hash, `is_super_admin` |
| restaurants | profile, `is_active` (admin suspend), `next_order_no`, `next_bill_no` counters |
| restaurant_memberships | user ↔ restaurant, role; unique(user, restaurant). **Tenant source of truth** |
| restaurant_settings | 1:1 restaurant; GST on/off, default rate, inclusive, IGST, max discount %, receipt footer, currency, timezone |
| refresh_tokens | hashed token, `family_id`, audience, expiry, revoked_at (rotation + reuse detection) |
| password_reset_tokens | hashed, single-use, expiring |
| categories | restaurant_id, order, `is_active` (soft delete) |
| products | restaurant_id, category, price, optional gst_rate, `is_available`, `is_active` (soft delete) |
| restaurant_tables | unique(restaurant_id, table_number); table *status is derived*, not stored |
| orders | unique(restaurant_id, order_number); **partial unique index** `uq_one_active_order_per_table` on `table_id WHERE status IN ('running','bill_pending')` |
| order_items | snapshot of name, unit price, GST rate; `is_cancelled` kept for audit |
| bills | unique(restaurant, bill_number), unique(restaurant, idempotency_key), unique(order_id); full tax totals + `restaurant_snapshot` JSON + settings flags at issue time; void fields |
| bill_items | immutable snapshot lines with per-line discount, taxable, CGST/SGST/IGST |
| payments | how the customer paid the restaurant (record only) |
| plans | monthly/yearly price + duration days, features JSON, active |
| subscriptions | one current row per restaurant: plan, cycle, status, start/expiry, internal notes |
| subscription_payments | manual payments received: amount, method (upi/bank_transfer/cash), reference, date, verified_by/at, notes |
| audit_logs | actor, restaurant, action, entity, details JSON, ip, time |
| support_requests | restaurant, subject, message, status, admin_notes |

Tenancy: every restaurant-owned table carries `restaurant_id`, and every query filters on the restaurant derived from the caller's membership.
Historical integrity: bills/bill_items/order_items copy names, prices and tax at the time; products/tables/categories are soft-deleted only.

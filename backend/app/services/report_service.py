"""Reporting.

Policy (documented in documentation/requirements.md):
* Only bills with status 'final' count as sales. VOIDED bills are excluded from every total,
  but remain visible in bill history (clearly marked) and are reported separately as
  `voided_count` / `voided_total` so nothing disappears silently.
* A bill belongs to the day it was finalized, in the RESTAURANT's timezone.
"""
import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.models import Bill, BillItem, Order, Payment, RestaurantTable
from app.models.enums import ACTIVE_ORDER_STATUSES, BillStatus
from app.dependencies.auth import Tenant

ZERO = Decimal("0.00")
MAX_RANGE_DAYS = 366


def money(v) -> str:
    return f"{Decimal(v or 0):.2f}"


def local_today(tz: ZoneInfo) -> date:
    return datetime.now(tz).date()


def resolve_range(tz_name: str, preset: str | None, start: date | None, end: date | None) -> tuple[date, date]:
    tz = ZoneInfo(tz_name)
    today = local_today(tz)
    preset = preset or "today"
    if preset == "today":
        return today, today
    if preset == "yesterday":
        y = today - timedelta(days=1)
        return y, y
    if preset == "last_7_days":
        return today - timedelta(days=6), today
    if preset == "last_30_days":
        return today - timedelta(days=29), today
    if preset == "this_month":
        return today.replace(day=1), today
    if preset == "custom":
        if not start or not end:
            raise bad_request("from and to dates are required for a custom range")
        if end < start:
            raise bad_request("'to' must be on or after 'from'")
        if (end - start).days > MAX_RANGE_DAYS:
            raise bad_request(f"Range cannot exceed {MAX_RANGE_DAYS} days")
        return start, end
    raise bad_request("Unknown range preset")


def utc_bounds(tz_name: str, start: date, end: date) -> tuple[datetime, datetime]:
    tz = ZoneInfo(tz_name)
    s = datetime.combine(start, time.min, tzinfo=tz).astimezone(timezone.utc)
    e = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
    return s, e


def sales_report(db: Session, t: Tenant, start: date, end: date, top_n: int = 10) -> dict:
    tz = ZoneInfo(t.settings.timezone)
    s, e = utc_bounds(t.settings.timezone, start, end)
    base = (Bill.restaurant_id == t.id, Bill.created_at >= s, Bill.created_at < e)

    rows = db.execute(select(Bill.created_at, Bill.grand_total, Bill.discount_amount, Bill.total_tax, Bill.status).where(*base)).all()
    total = discounts = tax = ZERO
    count = voided_count = 0
    voided_total = ZERO
    by_day: dict[date, dict] = {}
    d = start
    while d <= end:
        by_day[d] = {"date": d.isoformat(), "bills": 0, "total": ZERO}
        d += timedelta(days=1)
    for created, grand, disc, tx, status in rows:
        if status == BillStatus.voided.value:
            voided_count += 1
            voided_total += grand
            continue
        count += 1
        total += grand
        discounts += disc
        tax += tx
        day = created.astimezone(tz).date()
        if day in by_day:
            by_day[day]["bills"] += 1
            by_day[day]["total"] += grand

    # money per method comes from the Payment rows, so a bill paid half cash / half UPI counts in both
    methods: dict[str, dict] = {m: {"count": 0, "total": ZERO} for m in ("cash", "upi", "card")}
    for method, n, amount in db.execute(
        select(Payment.method, func.count(func.distinct(Payment.bill_id)), func.sum(Payment.amount))
        .join(Bill, Bill.id == Payment.bill_id).where(*base, Bill.status == BillStatus.final.value).group_by(Payment.method)
    ).all():
        if method in methods:
            methods[method] = {"count": int(n), "total": Decimal(amount or 0)}

    top = db.execute(
        select(BillItem.product_name, func.sum(BillItem.quantity).label("qty"), func.sum(BillItem.line_total).label("revenue"))
        .join(Bill, Bill.id == BillItem.bill_id)
        .where(*base, Bill.status == BillStatus.final.value)
        .group_by(BillItem.product_name)
        .order_by(func.sum(BillItem.quantity).desc(), BillItem.product_name)
        .limit(top_n)
    ).all()

    return {
        "from": start.isoformat(), "to": end.isoformat(), "timezone": t.settings.timezone,
        "total_sales": money(total), "bill_count": count,
        "average_bill_value": money(total / count) if count else "0.00",
        "total_discounts": money(discounts), "gst_collected": money(tax),
        "cash_sales": money(methods["cash"]["total"]), "upi_sales": money(methods["upi"]["total"]), "card_sales": money(methods["card"]["total"]),
        "voided_count": voided_count, "voided_total": money(voided_total),
        "payment_methods": [{"method": m, "count": v["count"], "total": money(v["total"])} for m, v in methods.items()],
        "sales_by_day": [{"date": v["date"], "bills": v["bills"], "total": money(v["total"])} for v in by_day.values()],
        "top_products": [{"name": n, "quantity": int(q or 0), "revenue": money(r)} for n, q, r in top],
    }


def dashboard(db: Session, t: Tenant, start: date, end: date) -> dict:
    rep = sales_report(db, t, start, end, top_n=5)
    s, e = utc_bounds(t.settings.timezone, start, end)
    orders_in_range = db.scalar(select(func.count()).select_from(Order).where(Order.restaurant_id == t.id, Order.created_at >= s, Order.created_at < e)) or 0
    active = db.execute(select(Order.status, func.count()).where(Order.restaurant_id == t.id, Order.order_type == "dine_in", Order.status.in_(ACTIVE_ORDER_STATUSES)).group_by(Order.status)).all()
    active_map = {k: v for k, v in active}
    total_tables = db.scalar(select(func.count()).select_from(RestaurantTable).where(RestaurantTable.restaurant_id == t.id, RestaurantTable.is_active.is_(True))) or 0
    occupied = active_map.get("running", 0)
    pending = active_map.get("bill_pending", 0)
    recent_bills = db.scalars(select(Bill).where(Bill.restaurant_id == t.id).order_by(Bill.created_at.desc()).limit(6)).all()
    recent_orders = db.execute(
        select(Order, func.coalesce(RestaurantTable.table_number, "Parcel")).outerjoin(RestaurantTable, RestaurantTable.id == Order.table_id)
        .where(Order.restaurant_id == t.id).order_by(Order.created_at.desc()).limit(6)
    ).all()
    return {
        "range": {"from": rep["from"], "to": rep["to"]},
        "cards": {
            "sales": rep["total_sales"], "bills": rep["bill_count"], "orders": orders_in_range,
            "average_bill_value": rep["average_bill_value"],
            "active_tables": occupied + pending, "pending_bills": pending,
        },
        "sales_by_day": rep["sales_by_day"], "payment_methods": rep["payment_methods"], "top_products": rep["top_products"],
        "table_occupancy": {"total": total_tables, "occupied": occupied, "bill_pending": pending, "available": max(0, total_tables - occupied - pending)},
        "recent_bills": [{"id": str(b.id), "bill_number": b.bill_number, "table_number": b.table_number, "grand_total": money(b.grand_total),
                          "payment_method": b.payment_method, "status": b.status, "created_at": b.created_at.isoformat()} for b in recent_bills],
        "recent_orders": [{"id": str(o.id), "order_number": o.order_number, "table_number": tn, "status": o.status,
                           "subtotal": money(o.subtotal), "created_at": o.created_at.isoformat()} for o, tn in recent_orders],
    }


def bills_csv(db: Session, t: Tenant, start: date, end: date) -> str:
    tz = ZoneInfo(t.settings.timezone)
    s, e = utc_bounds(t.settings.timezone, start, end)
    bills = db.scalars(select(Bill).where(Bill.restaurant_id == t.id, Bill.created_at >= s, Bill.created_at < e).order_by(Bill.created_at)).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Bill No", "Date", "Time", "Order No", "Table", "Status", "Payment", "Subtotal", "Discount", "Taxable", "CGST", "SGST", "IGST", "Total Tax", "Grand Total"])
    for b in bills:
        local = b.created_at.astimezone(tz)
        w.writerow([b.bill_number, local.date().isoformat(), local.strftime("%H:%M"), b.order_number, _csv_safe(b.table_number), b.status, b.payment_method,
                    money(b.subtotal), money(b.discount_amount), money(b.taxable_amount), money(b.cgst), money(b.sgst), money(b.igst), money(b.total_tax), money(b.grand_total)])
    return buf.getvalue()


def _csv_safe(v: str) -> str:
    # neutralise spreadsheet formula injection
    return "'" + v if v and v[0] in "=+-@" else v

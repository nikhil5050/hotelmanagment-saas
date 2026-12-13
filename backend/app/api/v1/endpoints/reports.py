from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import bad_request
from app.dependencies.auth import Tenant, get_tenant
from app.services import report_service as rs

router = APIRouter(prefix="/reports", tags=["reports"])


def _range(t: Tenant, preset, d_from, d_to):
    return rs.resolve_range(t.settings.timezone, preset, d_from, d_to)


@router.get("/dashboard")
def dashboard(preset: str = "today", date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
              t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    s, e = _range(t, preset, date_from, date_to)
    return rs.dashboard(db, t, s, e)


@router.get("/daily")
def daily(day: date | None = Query(None, alias="date"), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    d = day or rs.local_today(__import__("zoneinfo").ZoneInfo(t.settings.timezone))
    return rs.sales_report(db, t, d, d)


@router.get("/weekly")
def weekly(day: date | None = Query(None, alias="date"), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Week = Monday..Sunday containing `date` (default: this week)."""
    d = day or rs.local_today(__import__("zoneinfo").ZoneInfo(t.settings.timezone))
    start = d - timedelta(days=d.weekday())
    return rs.sales_report(db, t, start, start + timedelta(days=6))


@router.get("/monthly")
def monthly(month: str | None = Query(None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    if month:
        y, m = map(int, month.split("-"))
        start = date(y, m, 1)
    else:
        today = rs.local_today(__import__("zoneinfo").ZoneInfo(t.settings.timezone))
        start = today.replace(day=1)
    nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return rs.sales_report(db, t, start, nxt - timedelta(days=1))


@router.get("/custom")
def custom(date_from: date = Query(..., alias="from"), date_to: date = Query(..., alias="to"), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    s, e = rs.resolve_range(t.settings.timezone, "custom", date_from, date_to)
    return rs.sales_report(db, t, s, e)


@router.get("/payment-methods")
def payment_methods(preset: str = "today", date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
                    t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    s, e = _range(t, preset, date_from, date_to)
    return rs.sales_report(db, t, s, e)["payment_methods"]


@router.get("/top-products")
def top_products(preset: str = "last_30_days", date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
                 limit: int = Query(10, ge=1, le=50), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    s, e = _range(t, preset, date_from, date_to)
    return rs.sales_report(db, t, s, e, top_n=limit)["top_products"]


@router.get("/export.csv")
def export_csv(date_from: date = Query(..., alias="from"), date_to: date = Query(..., alias="to"), t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Allowed even after subscription expiry (data export is a guaranteed right)."""
    s, e = rs.resolve_range(t.settings.timezone, "custom", date_from, date_to)
    body = rs.bills_csv(db, t, s, e)
    return Response(body, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="bills_{s}_{e}.csv"'})

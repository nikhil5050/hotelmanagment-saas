import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import Tenant, client_ip, get_tenant, require_active_subscription
from app.models import Bill, Payment
from app.schemas.billing import BillFinalizeIn, BillLine, BillOut, BillPreviewIn, BillPreviewOut, BillSummary, VoidIn
from app.schemas.common import Page
from app.services import billing_service, report_service

router = APIRouter(prefix="/bills", tags=["billing"])


def _bill_out(b: Bill, t: Tenant) -> BillOut:
    out = BillOut.model_validate(b)
    out.timezone = (b.restaurant_snapshot or {}).get("timezone") or t.settings.timezone
    return out


@router.post("/preview", response_model=BillPreviewOut)
def preview(data: BillPreviewIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    order, c = billing_service.preview(db, t, data.order_id, data.discount)
    return BillPreviewOut(
        order_id=order.id, order_number=order.order_number, table_number=order.bill_place,
        items=[BillLine(product_name=l.name, quantity=l.quantity, unit_price=l.unit_price, line_total=l.line_total, discount_amount=l.discount_amount,
                        taxable_amount=l.taxable_amount, gst_rate=l.gst_rate, cgst=l.cgst, sgst=l.sgst, igst=l.igst, notes=l.notes) for l in c.lines],
        subtotal=c.subtotal, discount_amount=c.discount_amount, taxable_amount=c.taxable_amount, cgst=c.cgst, sgst=c.sgst, igst=c.igst,
        total_tax=c.total_tax, grand_total=c.grand_total, gst_enabled=t.settings.gst_enabled, tax_inclusive=t.settings.tax_inclusive,
    )


@router.post("/finalize", response_model=BillOut)
def finalize(data: BillFinalizeIn, response: Response, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    bill, created = billing_service.finalize(db, t, data)
    db.commit()
    response.status_code = 201 if created else 200  # a retry returns the SAME bill with 200
    return _bill_out(billing_service.get_bill(db, t.id, bill.id), t)


@router.get("", response_model=Page[BillSummary])
def list_bills(
    q: str | None = None, status: str | None = None, payment_method: str | None = None,
    date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
    sort: str = "newest", page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
    t: Tenant = Depends(get_tenant), db: Session = Depends(get_db),
):
    cond = [Bill.restaurant_id == t.id]
    if q:
        term = q.strip()
        like = f"%{term}%"
        c = [Bill.table_number.ilike(like)]
        if term.lstrip("#").isdigit():
            n = int(term.lstrip("#"))
            c += [Bill.bill_number == n, Bill.order_number == n]
        cond.append(or_(*c))
    if status:
        cond.append(Bill.status == status)
    if payment_method:
        if payment_method == "split":
            cond.append(Bill.payment_method == "split")
        else:  # a split bill counts under every method it was partly paid with
            cond.append(Bill.id.in_(select(Payment.bill_id).where(Payment.restaurant_id == t.id, Payment.method == payment_method)))
    if date_from or date_to:
        s, e = report_service.utc_bounds(t.settings.timezone, date_from or date_to, date_to or date_from)
        cond += [Bill.created_at >= s, Bill.created_at < e]
    order = {"newest": Bill.created_at.desc(), "oldest": Bill.created_at.asc(), "highest": Bill.grand_total.desc(), "lowest": Bill.grand_total.asc()}.get(sort, Bill.created_at.desc())
    total = db.scalar(select(func.count()).select_from(Bill).where(*cond)) or 0
    rows = db.scalars(select(Bill).where(*cond).order_by(order).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=rows, total=total, page=page, page_size=page_size)


@router.get("/{bill_id}", response_model=BillOut)
def get_bill(bill_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    return _bill_out(billing_service.get_bill(db, t.id, bill_id), t)


@router.get("/{bill_id}/print", response_model=BillOut)
def print_bill(bill_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Everything the 80mm receipt page needs, from the stored snapshot (never from live menu/settings).
    Works after subscription expiry so old bills can always be reprinted."""
    return _bill_out(billing_service.get_bill(db, t.id, bill_id), t)


@router.post("/{bill_id}/void", response_model=BillOut)
def void(bill_id: uuid.UUID, data: VoidIn, request: Request, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    # Authorization: only the restaurant OWNER role may void (membership role is checked server-side).
    from app.core.errors import forbidden
    from app.models import RestaurantMembership
    m = db.scalar(select(RestaurantMembership).where(RestaurantMembership.user_id == t.user.id, RestaurantMembership.restaurant_id == t.id))
    if not m or m.role != "owner":
        raise forbidden("Only the restaurant owner can void bills")
    bill = billing_service.void_bill(db, t, bill_id, data.reason, ip=client_ip(request))
    db.commit()
    return _bill_out(bill, t)

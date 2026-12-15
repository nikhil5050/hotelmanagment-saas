import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError, bad_request, conflict, not_found
from app.core.security import utcnow
from app.dependencies.auth import Tenant
from app.models import Bill, BillItem, Payment, Restaurant
from app.models.enums import ACTIVE_ORDER_STATUSES, BillStatus, OrderStatus
from app.services import audit, order_service
from app.services.billing_calc import CalcItem, CalcResult, DiscountError, calculate


def compute(t: Tenant, order, discount_type: str, discount_value: Decimal) -> CalcResult:
    items = [CalcItem(i.product_name, i.quantity, i.unit_price, i.gst_rate, i.notes) for i in order.items if not i.is_cancelled]
    s = t.settings
    try:
        return calculate(
            items, gst_enabled=s.gst_enabled, tax_inclusive=s.tax_inclusive, igst=s.igst_enabled,
            discount_type=discount_type, discount_value=discount_value, max_discount_percent=s.max_discount_percent,
        )
    except DiscountError as e:
        raise bad_request(str(e), "invalid_billing")


def preview(db: Session, t: Tenant, order_id, discount) -> tuple:
    order = order_service.get_order(db, t.id, order_id)
    if order.status not in ACTIVE_ORDER_STATUSES:
        raise bad_request("Order is already closed", "order_closed")
    return order, compute(t, order, discount.type.value, discount.value)


def _receipt_snapshot(t: Tenant) -> dict:
    r, s = t.restaurant, t.settings
    return {
        "name": r.name, "address": r.address, "contact_number": r.contact_number, "gstin": r.gstin,
        "logo_url": r.logo_url if s.show_logo_on_receipt else None, "footer": s.receipt_footer, "timezone": s.timezone,
    }


def _payment_split(data, grand_total: Decimal) -> list[tuple[str, Decimal]]:
    """[(method, amount)] that must add up to the bill total exactly - no part-paid bills."""
    if data.payments is None:
        return [(data.payment_method.value, grand_total)]
    split = [(p.method.value, p.amount.quantize(Decimal("0.01"))) for p in data.payments]
    paid = sum((a for _, a in split), Decimal("0.00"))
    if paid != grand_total:
        diff = grand_total - paid
        raise bad_request(f"Payments add up to {paid} but the bill total is {grand_total} ({'short by' if diff > 0 else 'over by'} {abs(diff)})", "payment_mismatch")
    return split


def finalize(db: Session, t: Tenant, data) -> tuple[Bill, bool]:
    """Returns (bill, created). Idempotent on (restaurant, idempotency_key).

    One transaction: lock order -> recompute on the server -> write bill, items, payment ->
    complete order. The order row lock + unique(order_id) + unique(idempotency_key) make
    double-clicks / retries / concurrent requests safe."""
    existing = db.scalar(select(Bill).where(Bill.restaurant_id == t.id, Bill.idempotency_key == data.idempotency_key).options(selectinload(Bill.items)))
    if existing:
        if existing.order_id != data.order_id:
            raise conflict("Idempotency key was already used for a different order", "idempotency_conflict")
        return existing, False

    order = order_service.get_order(db, t.id, data.order_id, lock=True)
    if order.status not in ACTIVE_ORDER_STATUSES:
        already = db.scalar(select(Bill).where(Bill.order_id == order.id).options(selectinload(Bill.items)))
        if already:
            raise conflict("This order has already been billed", "already_billed")
        raise bad_request("Order is not open for billing", "order_closed")

    calc = compute(t, order, data.discount.type.value, data.discount.value)
    payments = _payment_split(data, calc.grand_total)
    methods = {m for m, _ in payments}
    r = db.scalar(select(Restaurant).where(Restaurant.id == t.id).with_for_update())
    bill = Bill(
        restaurant_id=t.id, order_id=order.id, bill_number=r.next_bill_no, idempotency_key=data.idempotency_key,
        order_number=order.order_number, table_number=order.bill_place, status=BillStatus.final.value,
        subtotal=calc.subtotal, discount_type=data.discount.type.value, discount_value=data.discount.value,
        discount_amount=calc.discount_amount, taxable_amount=calc.taxable_amount, cgst=calc.cgst, sgst=calc.sgst,
        igst=calc.igst, total_tax=calc.total_tax, grand_total=calc.grand_total, gst_enabled=t.settings.gst_enabled,
        tax_inclusive=t.settings.tax_inclusive, payment_method=next(iter(methods)) if len(methods) == 1 else "split", currency=t.settings.currency,
        restaurant_snapshot=_receipt_snapshot(t), finalized_by=t.user.id,
    )
    r.next_bill_no += 1
    for pos, l in enumerate(calc.lines):
        bill.items.append(BillItem(
            restaurant_id=t.id, position=pos, product_name=l.name, quantity=l.quantity, unit_price=l.unit_price,
            line_total=l.line_total, discount_amount=l.discount_amount, taxable_amount=l.taxable_amount,
            gst_rate=l.gst_rate, cgst=l.cgst, sgst=l.sgst, igst=l.igst, notes=l.notes,
        ))
    for method, amount in payments:
        bill.payments.append(Payment(restaurant_id=t.id, method=method, amount=amount))
    order.status = OrderStatus.completed.value
    order.closed_at = utcnow()
    db.add(bill)
    audit.log_action(db, "bill.finalized", actor_id=t.user.id, restaurant_id=t.id, entity_type="bill", entity_id=bill.id,
                     details={"bill_number": bill.bill_number, "total": str(calc.grand_total), "method": bill.payment_method, "payments": [{"method": m, "amount": str(a)} for m, a in payments]})
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise conflict("This order has already been billed", "already_billed")
    return bill, True


def get_bill(db: Session, rid, bill_id) -> Bill:
    b = db.scalar(select(Bill).where(Bill.id == bill_id, Bill.restaurant_id == rid).options(selectinload(Bill.items)))
    if not b:
        raise not_found("Bill")
    return b


def void_bill(db: Session, t: Tenant, bill_id, reason: str, ip=None) -> Bill:
    b = db.scalar(select(Bill).where(Bill.id == bill_id, Bill.restaurant_id == t.id).options(selectinload(Bill.items)).with_for_update(of=Bill))
    if not b:
        raise not_found("Bill")
    if b.status == BillStatus.voided.value:
        raise conflict("Bill is already voided", "already_voided")
    b.status = BillStatus.voided.value
    b.voided_at = utcnow()
    b.voided_by = t.user.id
    b.void_reason = reason
    audit.log_action(db, "bill.voided", actor_id=t.user.id, restaurant_id=t.id, entity_type="bill", entity_id=b.id,
                     details={"bill_number": b.bill_number, "total": str(b.grand_total), "reason": reason}, ip=ip)
    return b

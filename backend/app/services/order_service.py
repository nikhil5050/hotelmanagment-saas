import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import bad_request, conflict, not_found
from app.core.security import utcnow
from app.dependencies.auth import Tenant
from app.models import Order, OrderItem, Product, Restaurant, RestaurantTable
from app.models.enums import ACTIVE_ORDER_STATUSES, OrderStatus, OrderType
from app.services import audit

ZERO = Decimal("0.00")


def _actor(t: Tenant):
    return t.user.id if t.user else None  # guests ordering via QR have no user


def get_table(db: Session, rid, table_id) -> RestaurantTable:
    t = db.scalar(select(RestaurantTable).where(RestaurantTable.id == table_id, RestaurantTable.restaurant_id == rid))
    if not t:
        raise not_found("Table")
    return t


def active_order_for_table(db: Session, rid, table_id) -> Order | None:
    return db.scalar(
        select(Order)
        .where(Order.restaurant_id == rid, Order.table_id == table_id, Order.status.in_(ACTIVE_ORDER_STATUSES))
        .options(selectinload(Order.items), selectinload(Order.table))
    )


def get_order(db: Session, rid, order_id, *, lock: bool = False) -> Order:
    stmt = select(Order).where(Order.id == order_id, Order.restaurant_id == rid).options(selectinload(Order.items), selectinload(Order.table))
    if lock:
        stmt = stmt.with_for_update(of=Order)
    o = db.scalar(stmt)
    if not o:
        raise not_found("Order")
    return o


def recompute_subtotal(order: Order) -> None:
    order.subtotal = sum((i.line_total for i in order.items if not i.is_cancelled), ZERO)


def _snapshot_item(db: Session, t: Tenant, order: Order, item_in) -> None:
    p = db.scalar(select(Product).where(Product.id == item_in.product_id, Product.restaurant_id == t.id))
    if not p or not p.is_active:
        raise not_found("Product")
    if not p.is_available:
        raise bad_request(f"'{p.name}' is currently unavailable", "product_unavailable")
    rate = p.gst_rate if p.gst_rate is not None else t.settings.default_gst_rate
    existing = next((i for i in order.items if not i.is_cancelled and i.product_id == p.id and i.unit_price == p.price and i.kitchen_status == "pending" and (i.notes or None) == (item_in.notes or None)), None)
    if existing:
        existing.quantity += item_in.quantity
    else:
        order.items.append(OrderItem(
            restaurant_id=t.id, product_id=p.id, product_name=p.name, unit_price=p.price,
            gst_rate=rate, quantity=item_in.quantity, notes=item_in.notes,
            kitchen_status="pending" if t.settings.kitchen_enabled else "served",  # no kitchen => nothing to prepare
        ))


def _next_token(db: Session, t: Tenant) -> int:
    """Parcel token 1,2,3… restarting each local day. Caller holds the restaurant row lock, so no duplicates."""
    try:
        tz = ZoneInfo(t.settings.timezone)
    except Exception:
        tz = ZoneInfo("UTC")
    local_midnight = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
    last = db.scalar(select(func.max(Order.token_number)).where(
        Order.restaurant_id == t.id, Order.order_type == OrderType.parcel.value, Order.created_at >= local_midnight.astimezone(timezone.utc)))
    return (last or 0) + 1


def create_order(db: Session, t: Tenant, table_id, items, order_type: str = "dine_in", customer_name: str | None = None, customer_phone: str | None = None, source: str = "staff") -> Order:
    table = None
    if order_type == OrderType.parcel.value:
        table_id = None  # parcels have no table, so any number can be open at once
    else:
        table = get_table(db, t.id, table_id)
        if not table.is_active:
            raise bad_request("Table is inactive")
        if active_order_for_table(db, t.id, table.id):
            raise conflict("This table already has an active order. Add items to it instead.", "table_occupied")
    # lock the restaurant row so order numbers are gap-free and unique under concurrency
    r = db.scalar(select(Restaurant).where(Restaurant.id == t.id).with_for_update())
    order = Order(restaurant_id=t.id, table_id=table.id if table else None, order_type=order_type, order_number=r.next_order_no, status=OrderStatus.running.value, created_by=_actor(t), source=source,
                  customer_name=(customer_name or '').strip() or None, customer_phone=(customer_phone or '').strip() or None)
    r.next_order_no += 1
    if order_type == OrderType.parcel.value:
        order.token_number = _next_token(db, t)
    order.table = table
    db.add(order)
    for it in items:
        _snapshot_item(db, t, order, it)
    packing = t.settings.parcel_packing_charge
    if order_type == OrderType.parcel.value and packing and packing > 0:
        # a normal line so billing, GST and receipts need no special case; never shown in the kitchen
        order.items.append(OrderItem(restaurant_id=t.id, product_id=None, product_name="Packing charge", unit_price=packing,
                                     gst_rate=t.settings.default_gst_rate, quantity=1, kitchen_status="served"))
    db.flush()
    recompute_subtotal(order)
    audit.log_action(db, "order.created", actor_id=_actor(t), restaurant_id=t.id, entity_type="order", entity_id=order.id,
                     details={"order_number": order.order_number, "table": order.table_number, "type": order_type})
    try:
        db.flush()
    except IntegrityError:  # the partial unique index caught a concurrent create
        db.rollback()
        raise conflict("This table already has an active order.", "table_occupied")
    return order


def _require_editable(order: Order) -> None:
    if order.status not in ACTIVE_ORDER_STATUSES:
        raise bad_request("This order is closed and can no longer be changed", "order_closed")


def add_items(db: Session, t: Tenant, order_id, items) -> Order:
    order = get_order(db, t.id, order_id, lock=True)
    _require_editable(order)
    for it in items:
        _snapshot_item(db, t, order, it)
    if order.status == OrderStatus.bill_pending.value:
        order.status = OrderStatus.running.value  # more food ordered after bill was requested
    db.flush()
    recompute_subtotal(order)
    audit.log_action(db, "order.items_added", actor_id=_actor(t), restaurant_id=t.id, entity_type="order", entity_id=order.id,
                     details={"table": order.table_number, "order_number": order.order_number, "items": [{"product_id": str(i.product_id), "qty": i.quantity} for i in items]})
    return order


def update_item(db: Session, t: Tenant, order_id, item_id, quantity: int | None, notes: str | None, notes_given: bool) -> Order:
    order = get_order(db, t.id, order_id, lock=True)
    _require_editable(order)
    item = next((i for i in order.items if i.id == item_id and not i.is_cancelled), None)
    if not item:
        raise not_found("Order item")
    before = {"quantity": item.quantity, "notes": item.notes}
    if quantity is not None:
        item.quantity = quantity
    if notes_given:
        item.notes = notes
    recompute_subtotal(order)
    audit.log_action(db, "order.item_updated", actor_id=_actor(t), restaurant_id=t.id, entity_type="order_item", entity_id=item.id,
                     details={"order_id": str(order.id), "before": before, "after": {"quantity": item.quantity, "notes": item.notes}})
    return order


def remove_item(db: Session, t: Tenant, order_id, item_id) -> Order:
    order = get_order(db, t.id, order_id, lock=True)
    _require_editable(order)
    item = next((i for i in order.items if i.id == item_id and not i.is_cancelled), None)
    if not item:
        raise not_found("Order item")
    if sum(1 for i in order.items if not i.is_cancelled) == 1:
        raise bad_request("Cannot remove the last item. Cancel the order instead.", "last_item")
    item.is_cancelled = True  # kept (not deleted) for the audit trail
    recompute_subtotal(order)
    audit.log_action(db, "order.item_removed", actor_id=_actor(t), restaurant_id=t.id, entity_type="order_item", entity_id=item.id,
                     details={"order_id": str(order.id), "product": item.product_name, "quantity": item.quantity})
    return order


def request_bill(db: Session, t: Tenant, order_id) -> Order:
    order = get_order(db, t.id, order_id, lock=True)
    _require_editable(order)
    order.status = OrderStatus.bill_pending.value
    audit.log_action(db, "order.bill_requested", actor_id=_actor(t), restaurant_id=t.id, entity_type="order", entity_id=order.id,
                     details={"table": order.table_number, "order_number": order.order_number})
    return order


def cancel_order(db: Session, t: Tenant, order_id, reason: str | None) -> Order:
    order = get_order(db, t.id, order_id, lock=True)
    _require_editable(order)
    order.status = OrderStatus.cancelled.value
    order.closed_at = utcnow()
    audit.log_action(db, "order.cancelled", actor_id=_actor(t), restaurant_id=t.id, entity_type="order", entity_id=order.id, details={"reason": reason})
    return order

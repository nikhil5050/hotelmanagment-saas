import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.errors import bad_request
from app.dependencies.auth import Tenant, get_tenant, require_active_subscription
from app.core.security import utcnow
from app.models import AuditLog, Order
from app.schemas.common import Page
from app.schemas.orders import AddItems, ItemUpdate, OrderCreate, OrderOut, OrderStatusIn, OrderSummary
from app.services import order_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=Page[OrderSummary])
def list_orders(
    status: str | None = None, active_only: bool = False, order_type: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
    t: Tenant = Depends(get_tenant), db: Session = Depends(get_db),
):
    cond = [Order.restaurant_id == t.id]
    if status:
        cond.append(Order.status == status)
    if order_type:
        cond.append(Order.order_type == order_type)
    if active_only:
        cond.append(Order.status.in_(("running", "bill_pending")))
    total = db.scalar(select(func.count()).select_from(Order).where(*cond)) or 0
    rows = db.scalars(select(Order).where(*cond).options(selectinload(Order.items), selectinload(Order.table)).order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=rows, total=total, page=page, page_size=page_size)


GUEST_ACTIONS = ("order.created", "order.items_added", "order.bill_requested")


@router.get("/qr-alerts")
def qr_alerts(since: datetime | None = None, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Guest (QR) activity since a cursor, for the staff sound alert. Guest actions are audit rows with no actor.
    First call (no `since`) just returns the cursor so old activity never rings. Send back `cursor` next time."""
    now = utcnow()
    if since is None:
        return {"events": [], "cursor": now}
    rows = db.scalars(select(AuditLog).where(
        AuditLog.restaurant_id == t.id, AuditLog.actor_user_id.is_(None), AuditLog.action.in_(GUEST_ACTIONS), AuditLog.created_at > since,
    ).order_by(AuditLog.created_at).limit(50)).all()
    events = [{"kind": "bill" if r.action == "order.bill_requested" else "order", "table": (r.details or {}).get("table"),
               "order_number": (r.details or {}).get("order_number"), "new": r.action == "order.created", "at": r.created_at} for r in rows]
    return {"events": events, "cursor": rows[-1].created_at if rows else since}


@router.post("", response_model=OrderOut, status_code=201)
def create_order(data: OrderCreate, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    order = order_service.create_order(db, t, data.table_id, data.items, data.order_type, data.customer_name, data.customer_phone)
    db.commit()
    return order_service.get_order(db, t.id, order.id)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    return order_service.get_order(db, t.id, order_id)


@router.post("/{order_id}/items", response_model=OrderOut)
def add_items(order_id: uuid.UUID, data: AddItems, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    order_service.add_items(db, t, order_id, data.items)
    db.commit()
    return order_service.get_order(db, t.id, order_id)


@router.patch("/{order_id}/items/{item_id}", response_model=OrderOut)
def update_item(order_id: uuid.UUID, item_id: uuid.UUID, data: ItemUpdate, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    order_service.update_item(db, t, order_id, item_id, data.quantity, data.notes, "notes" in data.model_fields_set)
    db.commit()
    return order_service.get_order(db, t.id, order_id)


@router.delete("/{order_id}/items/{item_id}", response_model=OrderOut)
def remove_item(order_id: uuid.UUID, item_id: uuid.UUID, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    order_service.remove_item(db, t, order_id, item_id)
    db.commit()
    return order_service.get_order(db, t.id, order_id)


@router.patch("/{order_id}/status", response_model=OrderOut)
def set_status(order_id: uuid.UUID, data: OrderStatusIn, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    # "completed" can only be reached by finalizing a bill, so billing can never be bypassed.
    if data.status != "cancelled":
        raise bad_request("Orders can only be cancelled here. Use bill finalization to complete an order.", "invalid_status")
    order_service.cancel_order(db, t, order_id, data.reason)
    db.commit()
    return order_service.get_order(db, t.id, order_id)


@router.post("/{order_id}/request-bill", response_model=OrderOut)
def request_bill(order_id: uuid.UUID, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    order_service.request_bill(db, t, order_id)
    db.commit()
    return order_service.get_order(db, t.id, order_id)

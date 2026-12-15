import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.errors import not_found
from app.dependencies.auth import Tenant, get_tenant, require_active_subscription
from app.models import Order, OrderItem
from app.models.enums import ACTIVE_ORDER_STATUSES
from app.schemas.common import ORM

router = APIRouter(prefix="/kitchen", tags=["kitchen"])

# order in which an item moves through the kitchen
FLOW = ("pending", "preparing", "ready", "served")
KStatus = Literal["pending", "preparing", "ready", "served"]


class KitchenItem(ORM):
    id: uuid.UUID
    product_name: str
    quantity: int
    notes: str | None
    kitchen_status: str


class KitchenTicket(BaseModel):
    order_id: uuid.UUID
    order_number: int
    table_number: str
    order_type: str
    customer_name: str | None
    token: str | None
    source: str  # staff | qr
    created_at: datetime
    stage: str  # new | preparing | ready - the ticket's column on the board
    items: list[KitchenItem]


class ItemStatusIn(BaseModel):
    status: KStatus


class TicketStatusIn(BaseModel):
    status: Literal["preparing", "ready", "served"]


def _stage(items) -> str:
    states = {i.kitchen_status for i in items}
    if "pending" in states:
        return "new"
    return "preparing" if "preparing" in states else "ready"


@router.get("/tickets", response_model=list[KitchenTicket])
def tickets(t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Open orders that still have food to prepare or hand over, oldest first."""
    if not t.settings.kitchen_enabled:
        return []
    orders = db.scalars(
        select(Order).where(Order.restaurant_id == t.id, Order.status.in_(ACTIVE_ORDER_STATUSES))
        .options(selectinload(Order.items), selectinload(Order.table)).order_by(Order.created_at)
    ).all()
    out = []
    for o in orders:
        todo = [i for i in o.items if not i.is_cancelled and i.kitchen_status != "served"]
        if todo:
            out.append(KitchenTicket(order_id=o.id, order_number=o.order_number, table_number=o.table_number, order_type=o.order_type,
                                     customer_name=o.customer_name, token=o.token, source=o.source, created_at=o.created_at, stage=_stage(todo), items=todo))
    return out


@router.patch("/items/{item_id}", response_model=KitchenItem)
def set_item_status(item_id: uuid.UUID, data: ItemStatusIn, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    item = db.scalar(select(OrderItem).where(OrderItem.id == item_id, OrderItem.restaurant_id == t.id, OrderItem.is_cancelled.is_(False)))
    if not item:
        raise not_found("Order item")
    item.kitchen_status = data.status
    db.commit()
    return item


@router.post("/orders/{order_id}/status", response_model=list[KitchenItem])
def set_ticket_status(order_id: uuid.UUID, data: TicketStatusIn, t: Tenant = Depends(require_active_subscription), db: Session = Depends(get_db)):
    """Move every item that is behind the target stage up to it (never moves an item backwards)."""
    order = db.scalar(select(Order).where(Order.id == order_id, Order.restaurant_id == t.id).options(selectinload(Order.items)))
    if not order:
        raise not_found("Order")
    target = FLOW.index(data.status)
    changed = []
    for i in order.items:
        if not i.is_cancelled and FLOW.index(i.kitchen_status) < target:
            i.kitchen_status = data.status
            changed.append(i)
    db.commit()
    return changed

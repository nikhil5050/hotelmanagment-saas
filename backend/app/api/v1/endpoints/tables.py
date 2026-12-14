import secrets
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import bad_request, conflict
from app.dependencies.auth import Tenant, get_tenant
from app.models import Order, RestaurantTable
from app.models.enums import ACTIVE_ORDER_STATUSES, OrderStatus
from app.schemas.common import Message
from app.schemas.orders import OrderOut, TableIn, TableOut, TableUpdate
from app.services import audit, order_service

router = APIRouter(tags=["tables"])


def _table_out(table: RestaurantTable, order: Order | None) -> TableOut:
    # Status is DERIVED from the active order - never stored, so it cannot drift.
    status = "available"
    if order is not None:
        status = "bill_pending" if order.status == OrderStatus.bill_pending.value else "occupied"
    return TableOut(
        id=table.id, table_number=table.table_number, capacity=table.capacity, is_active=table.is_active, qr_token=table.qr_token, status=status,
        active_order_id=order.id if order else None, active_order_total=order.subtotal if order else None, active_since=order.created_at if order else None,
    )


@router.get("/tables", response_model=list[TableOut])
def list_tables(include_inactive: bool = False, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    q = select(RestaurantTable).where(RestaurantTable.restaurant_id == t.id)
    if not include_inactive:
        q = q.where(RestaurantTable.is_active.is_(True))
    tables = db.scalars(q).all()
    tables.sort(key=lambda x: (len(x.table_number), x.table_number))  # T2 before T10
    active = {o.table_id: o for o in db.scalars(select(Order).where(Order.restaurant_id == t.id, Order.status.in_(ACTIVE_ORDER_STATUSES)))}
    return [_table_out(tb, active.get(tb.id)) for tb in tables]


@router.post("/tables", response_model=TableOut, status_code=201)
def create_table(data: TableIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    number = data.table_number.strip()
    if db.scalar(select(RestaurantTable.id).where(RestaurantTable.restaurant_id == t.id, RestaurantTable.table_number == number)):
        raise conflict(f"Table {number} already exists", "duplicate_table")
    table = RestaurantTable(restaurant_id=t.id, table_number=number, capacity=data.capacity)
    db.add(table)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict(f"Table {number} already exists", "duplicate_table")
    return _table_out(table, None)


@router.put("/tables/{table_id}", response_model=TableOut)
def update_table(table_id: uuid.UUID, data: TableUpdate, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    table = order_service.get_table(db, t.id, table_id)
    active = order_service.active_order_for_table(db, t.id, table.id)
    if data.table_number is not None and data.table_number.strip() != table.table_number:
        number = data.table_number.strip()
        if db.scalar(select(RestaurantTable.id).where(RestaurantTable.restaurant_id == t.id, RestaurantTable.table_number == number, RestaurantTable.id != table.id)):
            raise conflict(f"Table {number} already exists", "duplicate_table")
        table.table_number = number
    if data.capacity is not None:
        table.capacity = data.capacity
    if data.is_active is False and active:
        raise bad_request("Cannot deactivate a table that has an active order", "table_in_use")
    if data.is_active is not None:
        table.is_active = data.is_active
    db.commit()
    return _table_out(table, active)


@router.delete("/tables/{table_id}", response_model=Message)
def deactivate_table(table_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    table = order_service.get_table(db, t.id, table_id)
    if order_service.active_order_for_table(db, t.id, table.id):
        raise bad_request("Cannot deactivate a table that has an active order", "table_in_use")
    table.is_active = False  # soft: old orders/bills still reference it
    db.commit()
    return Message(message="Table deactivated")


@router.post("/tables/{table_id}/regenerate-qr", response_model=TableOut)
def regenerate_qr(table_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Issue a fresh QR token. The old printed QR stops working immediately (use if a QR was leaked or photographed)."""
    table = order_service.get_table(db, t.id, table_id)
    table.qr_token = secrets.token_urlsafe(16)
    audit.log_action(db, "table.qr_regenerated", actor_id=t.user.id, restaurant_id=t.id, entity_type="table", entity_id=table.id)
    db.commit()
    return _table_out(table, order_service.active_order_for_table(db, t.id, table.id))


@router.get("/tables/{table_id}/current-order", response_model=OrderOut | None)
def current_order(table_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    table = order_service.get_table(db, t.id, table_id)
    return order_service.active_order_for_table(db, t.id, table.id)

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import ORM, Money


class TableIn(BaseModel):
    table_number: str = Field(min_length=1, max_length=20)
    capacity: int = Field(default=4, ge=1, le=100)


class TableUpdate(BaseModel):
    table_number: str | None = Field(default=None, min_length=1, max_length=20)
    capacity: int | None = Field(default=None, ge=1, le=100)
    is_active: bool | None = None


class OrderItemOut(ORM):
    id: uuid.UUID
    product_id: uuid.UUID | None
    product_name: str
    unit_price: Money
    gst_rate: Decimal
    quantity: int
    notes: str | None
    line_total: Money
    is_cancelled: bool


class OrderOut(ORM):
    id: uuid.UUID
    order_number: int
    table_id: uuid.UUID
    table_number: str
    status: str
    subtotal: Money
    created_at: datetime
    closed_at: datetime | None
    items: list[OrderItemOut]


class OrderSummary(ORM):
    id: uuid.UUID
    order_number: int
    table_number: str
    status: str
    subtotal: Money
    item_count: int
    created_at: datetime


class TableOut(ORM):
    id: uuid.UUID
    table_number: str
    capacity: int
    is_active: bool
    status: str  # computed: available | occupied | bill_pending
    active_order_id: uuid.UUID | None = None
    active_order_total: Money | None = None
    active_since: datetime | None = None


class ItemIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=999)
    notes: str | None = Field(default=None, max_length=300)


class OrderCreate(BaseModel):
    table_id: uuid.UUID
    items: list[ItemIn] = Field(min_length=1, max_length=100)


class AddItems(BaseModel):
    items: list[ItemIn] = Field(min_length=1, max_length=100)


class ItemUpdate(BaseModel):
    quantity: int | None = Field(default=None, ge=1, le=999)
    notes: str | None = Field(default=None, max_length=300)


class OrderStatusIn(BaseModel):
    status: str  # only "cancelled" allowed manually
    reason: str | None = Field(default=None, max_length=300)

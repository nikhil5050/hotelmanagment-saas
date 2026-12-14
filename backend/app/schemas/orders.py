import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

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
    kitchen_status: str


class OrderOut(ORM):
    id: uuid.UUID
    order_number: int
    table_id: uuid.UUID | None
    table_number: str
    order_type: str
    customer_name: str | None
    customer_phone: str | None
    token: str | None
    source: str
    kitchen_stage: str
    status: str
    subtotal: Money
    created_at: datetime
    closed_at: datetime | None
    items: list[OrderItemOut]


class OrderSummary(ORM):
    id: uuid.UUID
    order_number: int
    table_number: str
    order_type: str
    customer_name: str | None
    token: str | None
    source: str
    kitchen_stage: str
    status: str
    subtotal: Money
    item_count: int
    created_at: datetime


class TableOut(ORM):
    id: uuid.UUID
    table_number: str
    capacity: int
    is_active: bool
    qr_token: str
    status: str  # computed: available | occupied | bill_pending
    active_order_id: uuid.UUID | None = None
    active_order_total: Money | None = None
    active_since: datetime | None = None


class ItemIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=999)
    notes: str | None = Field(default=None, max_length=300)


class OrderCreate(BaseModel):
    table_id: uuid.UUID | None = None  # required for dine_in, ignored for parcel
    order_type: Literal["dine_in", "parcel"] = "dine_in"
    customer_name: str | None = Field(default=None, max_length=100)
    customer_phone: str | None = Field(default=None, max_length=20)
    items: list[ItemIn] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _check(self):
        if self.order_type == "dine_in" and self.table_id is None:
            raise ValueError("table_id is required for dine-in orders")
        return self


class AddItems(BaseModel):
    items: list[ItemIn] = Field(min_length=1, max_length=100)


class ItemUpdate(BaseModel):
    quantity: int | None = Field(default=None, ge=1, le=999)
    notes: str | None = Field(default=None, max_length=300)


class OrderStatusIn(BaseModel):
    status: str  # only "cancelled" allowed manually
    reason: str | None = Field(default=None, max_length=300)

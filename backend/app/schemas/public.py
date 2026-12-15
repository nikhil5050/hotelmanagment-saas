import uuid
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import ORM, Money
from app.schemas.orders import ItemIn


class PublicProduct(ORM):
    id: uuid.UUID
    name: str
    description: str | None
    image_url: str | None
    price: Money
    is_available: bool


class PublicCategory(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None = None
    products: list[PublicProduct]


class PublicOrderItem(ORM):
    product_name: str
    quantity: int
    notes: str | None
    line_total: Money
    kitchen_status: str


class PublicOrder(ORM):
    order_number: int
    status: str  # running | bill_pending
    kitchen_stage: str
    subtotal: Money
    items: list[PublicOrderItem]


class PublicMenu(BaseModel):
    restaurant_name: str
    logo_url: str | None
    currency: str
    table_number: str
    kitchen_enabled: bool = True  # false => don't show kitchen progress to guests
    can_order: bool  # false when the subscription lapsed / restaurant suspended
    categories: list[PublicCategory]
    order: PublicOrder | None


class GuestOrderIn(BaseModel):
    items: list[ItemIn] = Field(min_length=1, max_length=30)
    customer_name: str | None = Field(default=None, max_length=100)

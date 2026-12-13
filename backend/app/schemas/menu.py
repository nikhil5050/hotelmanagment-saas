import uuid
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import ORM, Money


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    image_url: str | None = Field(default=None, max_length=500)
    display_order: int = Field(default=0, ge=0, le=100000)
    is_active: bool = True


class CategoryOut(ORM):
    id: uuid.UUID
    name: str
    description: str | None
    image_url: str | None
    display_order: int
    is_active: bool


class ProductIn(BaseModel):
    category_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = Field(default=None, max_length=500)
    price: Decimal = Field(ge=0, le=Decimal("9999999.99"), decimal_places=2)
    gst_rate: Decimal | None = Field(default=None, ge=0, le=28)
    is_available: bool = True


class ProductOut(ORM):
    id: uuid.UUID
    category_id: uuid.UUID
    name: str
    description: str | None
    image_url: str | None
    price: Money
    gst_rate: Decimal | None
    is_available: bool
    is_active: bool


class AvailabilityIn(BaseModel):
    is_available: bool

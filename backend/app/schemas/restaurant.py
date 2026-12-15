import uuid
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORM, Money


class RestaurantOut(ORM):
    id: uuid.UUID
    name: str
    logo_url: str | None
    contact_number: str | None
    email: str | None
    address: str | None
    gstin: str | None


class RestaurantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    logo_url: str | None = Field(default=None, max_length=500)
    contact_number: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=1000)
    gstin: str | None = Field(default=None, max_length=15)

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v):
        if v in (None, ""):
            return None
        v = v.upper().strip()
        import re
        if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", v):
            raise ValueError("Invalid GSTIN format")
        return v


class SettingsOut(ORM):
    currency: str
    timezone: str
    gst_enabled: bool
    default_gst_rate: Decimal
    tax_inclusive: bool
    igst_enabled: bool
    max_discount_percent: Decimal
    receipt_footer: str | None
    show_logo_on_receipt: bool
    parcel_packing_charge: Decimal
    kitchen_enabled: bool


class SettingsUpdate(BaseModel):
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = None
    gst_enabled: bool | None = None
    default_gst_rate: Decimal | None = Field(default=None, ge=0, le=28)
    tax_inclusive: bool | None = None
    igst_enabled: bool | None = None
    max_discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
    receipt_footer: str | None = Field(default=None, max_length=300)
    show_logo_on_receipt: bool | None = None
    parcel_packing_charge: Decimal | None = Field(default=None, ge=0, le=10000)
    kitchen_enabled: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _tz(cls, v):
        if v is None:
            return v
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(v)
        except Exception:
            raise ValueError("Unknown timezone")
        return v

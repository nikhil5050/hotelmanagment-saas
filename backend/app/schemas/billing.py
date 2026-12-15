import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import DiscountType, PaymentMethod
from app.schemas.common import ORM, Money


class DiscountIn(BaseModel):
    type: DiscountType = DiscountType.none
    value: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("9999999.99"))

    @model_validator(mode="after")
    def _chk(self):
        if self.type == DiscountType.percent and self.value > 100:
            raise ValueError("Percent discount cannot exceed 100")
        return self


class BillPreviewIn(BaseModel):
    order_id: uuid.UUID
    discount: DiscountIn = DiscountIn()


class PaymentIn(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(gt=0, le=Decimal("9999999.99"), decimal_places=2)


class PaymentOut(ORM):
    method: str
    amount: Money


class BillFinalizeIn(BaseModel):
    """Pay with ONE method (`payment_method`) or split the bill over several (`payments`, e.g. 500 cash + 300 UPI)."""

    order_id: uuid.UUID
    discount: DiscountIn = DiscountIn()
    payment_method: PaymentMethod | None = None
    payments: list[PaymentIn] | None = Field(default=None, min_length=1, max_length=3)
    idempotency_key: str = Field(min_length=8, max_length=100)

    @model_validator(mode="after")
    def _one_way_to_pay(self):
        if (self.payment_method is None) == (self.payments is None):
            raise ValueError("Send either payment_method or payments")
        if self.payments and len({p.method for p in self.payments}) != len(self.payments):
            raise ValueError("Each payment method can be used only once")
        return self


class VoidIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


class BillLine(BaseModel):
    product_name: str
    quantity: int
    unit_price: Money
    line_total: Money
    discount_amount: Money
    taxable_amount: Money
    gst_rate: Decimal
    cgst: Money
    sgst: Money
    igst: Money
    notes: str | None = None


class BillPreviewOut(BaseModel):
    order_id: uuid.UUID
    order_number: int
    table_number: str
    items: list[BillLine]
    subtotal: Money
    discount_amount: Money
    taxable_amount: Money
    cgst: Money
    sgst: Money
    igst: Money
    total_tax: Money
    grand_total: Money
    gst_enabled: bool
    tax_inclusive: bool


class BillItemOut(ORM, BillLine):
    pass


class BillSummary(ORM):
    id: uuid.UUID
    bill_number: int
    order_number: int
    table_number: str
    status: str
    grand_total: Money
    discount_amount: Money
    total_tax: Money
    payment_method: str
    created_at: datetime


class BillOut(BillSummary):
    subtotal: Money
    discount_type: str
    discount_value: Money
    taxable_amount: Money
    cgst: Money
    sgst: Money
    igst: Money
    gst_enabled: bool
    tax_inclusive: bool
    currency: str
    restaurant_snapshot: dict
    void_reason: str | None
    voided_at: datetime | None
    items: list[BillItemOut]
    payments: list[PaymentOut] = []
    timezone: str | None = None

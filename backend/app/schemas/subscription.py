import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import BillingCycle, SubscriptionPaymentMethod, SubscriptionStatus
from app.schemas.common import ORM, Money


class PlanIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    monthly_price: Decimal = Field(ge=0, decimal_places=2, le=Decimal("9999999.99"))
    yearly_price: Decimal = Field(ge=0, decimal_places=2, le=Decimal("9999999.99"))
    monthly_duration_days: int = Field(default=30, ge=1, le=400)
    yearly_duration_days: int = Field(default=365, ge=1, le=800)
    features: list[str] = []
    is_active: bool = True


class PlanOut(ORM):
    id: uuid.UUID
    name: str
    description: str | None
    monthly_price: Money
    yearly_price: Money
    monthly_duration_days: int
    yearly_duration_days: int
    features: list
    is_active: bool


class SubscriptionAssignIn(BaseModel):
    restaurant_id: uuid.UUID
    plan_id: uuid.UUID
    billing_cycle: BillingCycle = BillingCycle.monthly
    start_date: datetime | None = None
    status: SubscriptionStatus = SubscriptionStatus.active
    notes: str | None = None


class SubscriptionRenewIn(BaseModel):
    billing_cycle: BillingCycle | None = None
    extend_days: int | None = Field(default=None, ge=1, le=800)  # overrides plan duration
    notes: str | None = None


class SubscriptionActionIn(BaseModel):
    action: str  # suspend | cancel | reactivate | extend
    extend_days: int | None = Field(default=None, ge=1, le=800)
    expiry_date: datetime | None = None
    notes: str | None = None


class SubscriptionOut(BaseModel):
    id: uuid.UUID | None = None
    restaurant_id: uuid.UUID
    restaurant_name: str | None = None
    plan_id: uuid.UUID | None
    plan_name: str | None
    billing_cycle: str
    status: str  # effective status (expired computed from expiry date)
    stored_status: str
    start_date: datetime | None
    expiry_date: datetime | None
    days_remaining: int | None
    allows_write: bool
    notes: str | None = None


class SubscriptionPaymentIn(BaseModel):
    restaurant_id: uuid.UUID
    plan_id: uuid.UUID | None = None
    amount: Decimal = Field(gt=0, decimal_places=2, le=Decimal("9999999.99"))
    method: SubscriptionPaymentMethod
    reference_number: str | None = Field(default=None, max_length=100)
    payment_date: date
    notes: str | None = None
    verify: bool = False
    # optionally renew the subscription in the same step
    renew: bool = False
    billing_cycle: BillingCycle | None = None


class SubscriptionPaymentOut(ORM):
    id: uuid.UUID
    restaurant_id: uuid.UUID
    restaurant_name: str | None = None
    plan_id: uuid.UUID | None
    plan_name: str | None = None
    amount: Money
    method: str
    reference_number: str | None
    payment_date: date
    is_verified: bool
    verified_by: uuid.UUID | None
    verified_by_name: str | None = None
    verified_at: datetime | None
    notes: str | None
    created_at: datetime


class AdminRestaurantStatusIn(BaseModel):
    is_active: bool
    reason: str | None = Field(default=None, max_length=300)


class AdminRestaurantCreate(BaseModel):
    owner_name: str = Field(min_length=2)
    restaurant_name: str = Field(min_length=2)
    email: str
    phone: str
    password: str = Field(min_length=8, max_length=72)


class SupportIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=3, max_length=5000)


class SupportAdminUpdate(BaseModel):
    status: str | None = None
    admin_notes: str | None = None


class SupportOut(ORM):
    id: uuid.UUID
    restaurant_id: uuid.UUID
    restaurant_name: str | None = None
    subject: str
    message: str
    status: str
    admin_notes: str | None = None
    created_at: datetime

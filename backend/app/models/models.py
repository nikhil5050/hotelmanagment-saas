import secrets
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin, UTCDateTime

Money = Numeric(12, 2)


def fk(target: str, **kw):
    return mapped_column(Uuid, ForeignKey(target, **kw))


# ----------------------------------------------------------------- identity / tenancy
class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Restaurant(IdMixin, TimestampMixin, Base):
    __tablename__ = "restaurants"
    name: Mapped[str] = mapped_column(String(200))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    contact_number: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    gstin: Mapped[str | None] = mapped_column(String(15))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # admin suspend/restore
    # per-restaurant counters, incremented while the restaurant row is locked
    next_order_no: Mapped[int] = mapped_column(Integer, default=1)
    next_bill_no: Mapped[int] = mapped_column(Integer, default=1)
    settings: Mapped["RestaurantSettings"] = relationship(back_populates="restaurant", uselist=False)


class RestaurantMembership(IdMixin, TimestampMixin, Base):
    __tablename__ = "restaurant_memberships"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    role: Mapped[str] = mapped_column(String(20), default="owner")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    __table_args__ = (UniqueConstraint("user_id", "restaurant_id"), Index("ix_membership_user", "user_id"))


class RestaurantSettings(IdMixin, TimestampMixin, Base):
    __tablename__ = "restaurant_settings"
    restaurant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("restaurants.id", ondelete="CASCADE"), unique=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    gst_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    default_gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("5.00"))
    tax_inclusive: Mapped[bool] = mapped_column(Boolean, default=False)
    igst_enabled: Mapped[bool] = mapped_column(Boolean, default=False)  # inter-state: IGST instead of CGST+SGST
    max_discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("100.00"))
    receipt_footer: Mapped[str | None] = mapped_column(String(300), default="Thank you! Visit again.")
    show_logo_on_receipt: Mapped[bool] = mapped_column(Boolean, default=True)
    parcel_packing_charge: Mapped[Decimal] = mapped_column(Money, default=Decimal("0.00"), server_default="0")  # added to every parcel order
    # false => no kitchen display: new items skip the kitchen workflow and the Kitchen screen is hidden
    kitchen_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    restaurant: Mapped[Restaurant] = relationship(back_populates="settings")


class RefreshToken(IdMixin, Base):
    __tablename__ = "refresh_tokens"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    audience: Mapped[str] = mapped_column(String(10))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class PasswordResetToken(IdMixin, Base):
    __tablename__ = "password_reset_tokens"
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# ----------------------------------------------------------------- menu
class Category(IdMixin, TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (Index("ix_categories_restaurant", "restaurant_id"),)
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Product(IdMixin, TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (Index("ix_products_restaurant_cat", "restaurant_id", "category_id"),)
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    category_id: Mapped[uuid.UUID] = fk("categories.id")
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    price: Mapped[Decimal] = mapped_column(Money)
    gst_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # null => restaurant default
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # soft delete


class RestaurantTable(IdMixin, TimestampMixin, Base):
    __tablename__ = "restaurant_tables"
    __table_args__ = (UniqueConstraint("restaurant_id", "table_number", name="uq_table_number_per_restaurant"),)
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    table_number: Mapped[str] = mapped_column(String(20))
    capacity: Mapped[int] = mapped_column(Integer, default=4)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Unguessable token baked into the table's QR code (/t/<token>). Generated for every new table;
    # regenerating it invalidates old printed QR codes.
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=lambda: secrets.token_urlsafe(16))


# ----------------------------------------------------------------- orders & billing
class Order(IdMixin, TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "order_number", name="uq_order_number"),
        # DB-level guarantee: at most one active order per table
        Index(
            "uq_one_active_order_per_table",
            "table_id",
            unique=True,
            postgresql_where=text("status IN ('running','bill_pending')"),
            sqlite_where=text("status IN ('running','bill_pending')"),
        ),
        Index("ix_orders_restaurant_created", "restaurant_id", "created_at"),
    )
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    table_id: Mapped[uuid.UUID | None] = fk("restaurant_tables.id")  # NULL for parcel / takeaway orders
    order_type: Mapped[str] = mapped_column(String(20), default="dine_in", server_default="dine_in")  # dine_in | parcel
    customer_name: Mapped[str | None] = mapped_column(String(100))
    customer_phone: Mapped[str | None] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(10), default="staff", server_default="staff")  # staff | qr (guest scanned the table QR)
    token_number: Mapped[int | None] = mapped_column(Integer)  # parcel pickup token, restarts every day
    order_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="running")
    subtotal: Mapped[Decimal] = mapped_column(Money, default=Decimal("0.00"))
    created_by: Mapped[uuid.UUID | None] = fk("users.id")
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", order_by="OrderItem.created_at")
    table: Mapped[RestaurantTable | None] = relationship()

    @property
    def table_number(self) -> str:
        return self.table.table_number if self.table else "Parcel"

    @property
    def bill_place(self) -> str:
        """What the bill prints in the table slot: the table number, or 'Parcel P-12'."""
        return f"Parcel {self.token}" if self.token else self.table_number

    @property
    def token(self) -> str | None:
        return f"P-{self.token_number}" if self.token_number else None

    @property
    def kitchen_stage(self) -> str:
        """new | preparing | ready (food waiting to be handed over) | done (nothing left in the kitchen)."""
        states = {i.kitchen_status for i in self.items if not i.is_cancelled and i.kitchen_status != "served"}
        if not states:
            return "done"
        return "new" if "pending" in states else "preparing" if "preparing" in states else "ready"

    @property
    def item_count(self) -> int:
        return sum(i.quantity for i in self.items if not i.is_cancelled)


class OrderItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (Index("ix_order_items_order", "order_id"),)
    order_id: Mapped[uuid.UUID] = fk("orders.id", ondelete="CASCADE")
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    product_id: Mapped[uuid.UUID | None] = fk("products.id", ondelete="SET NULL")
    # snapshots - never change when the menu changes
    product_name: Mapped[str] = mapped_column(String(200))
    unit_price: Mapped[Decimal] = mapped_column(Money)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    quantity: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(String(300))
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False)  # kept for the audit trail
    # kitchen workflow: pending -> preparing -> ready -> served
    kitchen_status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    order: Mapped[Order] = relationship(back_populates="items")

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))


class Bill(IdMixin, TimestampMixin, Base):
    __tablename__ = "bills"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "bill_number", name="uq_bill_number"),
        UniqueConstraint("restaurant_id", "idempotency_key", name="uq_bill_idempotency"),
        UniqueConstraint("order_id", name="uq_bill_order"),
        Index("ix_bills_restaurant_created", "restaurant_id", "created_at"),
    )
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    order_id: Mapped[uuid.UUID] = fk("orders.id")
    bill_number: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    order_number: Mapped[int] = mapped_column(Integer)
    table_number: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="final")
    subtotal: Mapped[Decimal] = mapped_column(Money)
    discount_type: Mapped[str] = mapped_column(String(10), default="none")
    discount_value: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    discount_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    taxable_amount: Mapped[Decimal] = mapped_column(Money)
    cgst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    sgst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    igst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    total_tax: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    grand_total: Mapped[Decimal] = mapped_column(Money)
    gst_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    tax_inclusive: Mapped[bool] = mapped_column(Boolean, default=False)
    payment_method: Mapped[str] = mapped_column(String(10))  # cash | upi | card | split (several Payment rows)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    # snapshot of restaurant details printed on the receipt
    restaurant_snapshot: Mapped[dict] = mapped_column(JSON)
    finalized_by: Mapped[uuid.UUID | None] = fk("users.id")
    voided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    voided_by: Mapped[uuid.UUID | None] = fk("users.id")
    void_reason: Mapped[str | None] = mapped_column(String(300))
    items: Mapped[list["BillItem"]] = relationship(back_populates="bill", order_by="BillItem.position")
    payments: Mapped[list["Payment"]] = relationship(back_populates="bill")


class BillItem(IdMixin, Base):
    __tablename__ = "bill_items"
    bill_id: Mapped[uuid.UUID] = fk("bills.id", ondelete="CASCADE", )
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    position: Mapped[int] = mapped_column(Integer, default=0)
    product_name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Money)
    line_total: Mapped[Decimal] = mapped_column(Money)
    discount_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    taxable_amount: Mapped[Decimal] = mapped_column(Money)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    cgst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    sgst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    igst: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    notes: Mapped[str | None] = mapped_column(String(300))
    bill: Mapped[Bill] = relationship(back_populates="items")

    __table_args__ = (Index("ix_bill_items_bill", "bill_id"),)


class Payment(IdMixin, TimestampMixin, Base):
    """How a customer paid the restaurant. Record-keeping only - no gateway."""

    __tablename__ = "payments"
    bill_id: Mapped[uuid.UUID] = fk("bills.id", ondelete="CASCADE")
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    method: Mapped[str] = mapped_column(String(10))
    amount: Mapped[Decimal] = mapped_column(Money)
    bill: Mapped[Bill] = relationship(back_populates="payments")

    __table_args__ = (Index("ix_payments_restaurant", "restaurant_id"),)


# ----------------------------------------------------------------- SaaS subscriptions (manual)
class Plan(IdMixin, TimestampMixin, Base):
    __tablename__ = "plans"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    monthly_price: Mapped[Decimal] = mapped_column(Money)
    yearly_price: Mapped[Decimal] = mapped_column(Money)
    monthly_duration_days: Mapped[int] = mapped_column(Integer, default=30)
    yearly_duration_days: Mapped[int] = mapped_column(Integer, default=365)
    features: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Subscription(IdMixin, TimestampMixin, Base):
    """One current subscription per restaurant; changes are tracked in audit_logs + subscription_payments."""

    __tablename__ = "subscriptions"
    restaurant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("restaurants.id", ondelete="CASCADE"), unique=True)
    plan_id: Mapped[uuid.UUID | None] = fk("plans.id")
    billing_cycle: Mapped[str] = mapped_column(String(10), default="monthly")
    status: Mapped[str] = mapped_column(String(12), default="trial")
    start_date: Mapped[datetime | None] = mapped_column(UTCDateTime)
    expiry_date: Mapped[datetime | None] = mapped_column(UTCDateTime)
    notes: Mapped[str | None] = mapped_column(Text)  # internal admin notes
    plan: Mapped[Plan | None] = relationship()


class SubscriptionPayment(IdMixin, TimestampMixin, Base):
    __tablename__ = "subscription_payments"
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    subscription_id: Mapped[uuid.UUID | None] = fk("subscriptions.id")
    plan_id: Mapped[uuid.UUID | None] = fk("plans.id")
    amount: Mapped[Decimal] = mapped_column(Money)
    method: Mapped[str] = mapped_column(String(20))
    reference_number: Mapped[str | None] = mapped_column(String(100))
    payment_date: Mapped[date] = mapped_column(Date)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[uuid.UUID | None] = fk("users.id")
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    notes: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_sub_payments_restaurant", "restaurant_id"),)


class AuditLog(IdMixin, Base):
    __tablename__ = "audit_logs"
    actor_user_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    restaurant_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(50))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)


class SupportRequest(IdMixin, TimestampMixin, Base):
    __tablename__ = "support_requests"
    restaurant_id: Mapped[uuid.UUID] = fk("restaurants.id", ondelete="CASCADE")
    user_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL")
    subject: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="open")
    admin_notes: Mapped[str | None] = mapped_column(Text)

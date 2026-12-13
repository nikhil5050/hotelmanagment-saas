import enum


class StrEnum(str, enum.Enum):
    def __str__(self) -> str:
        return self.value


class Role(StrEnum):
    owner = "owner"


class OrderStatus(StrEnum):
    running = "running"
    bill_pending = "bill_pending"
    completed = "completed"
    cancelled = "cancelled"


ACTIVE_ORDER_STATUSES = (OrderStatus.running.value, OrderStatus.bill_pending.value)


class OrderType(StrEnum):
    dine_in = "dine_in"
    parcel = "parcel"


class KitchenStatus(StrEnum):
    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    served = "served"


class TableStatus(StrEnum):
    available = "available"
    occupied = "occupied"
    bill_pending = "bill_pending"


class BillStatus(StrEnum):
    final = "final"
    voided = "voided"


class PaymentMethod(StrEnum):
    cash = "cash"
    upi = "upi"
    card = "card"


class DiscountType(StrEnum):
    none = "none"
    amount = "amount"
    percent = "percent"


class SubscriptionStatus(StrEnum):
    trial = "trial"
    active = "active"
    expired = "expired"
    suspended = "suspended"
    cancelled = "cancelled"


class BillingCycle(StrEnum):
    monthly = "monthly"
    yearly = "yearly"


class SubscriptionPaymentMethod(StrEnum):
    upi = "upi"
    bank_transfer = "bank_transfer"
    cash = "cash"


class SupportStatus(StrEnum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"

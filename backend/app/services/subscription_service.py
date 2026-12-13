import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import bad_request, not_found
from app.core.security import utcnow
from app.models import Plan, Restaurant, Subscription, SubscriptionPayment
from app.models.enums import BillingCycle, SubscriptionStatus
from app.services import audit

WRITE_STATUSES = {SubscriptionStatus.trial.value, SubscriptionStatus.active.value}


def effective_status(sub: Subscription | None, now: datetime | None = None) -> str:
    """Stored status, except trial/active past their expiry date become 'expired'.
    Computed on read so no cron job is required for correctness."""
    if sub is None:
        return SubscriptionStatus.expired.value
    now = now or utcnow()
    if sub.status in WRITE_STATUSES and sub.expiry_date is not None and sub.expiry_date <= now:
        return SubscriptionStatus.expired.value
    return sub.status


def allows_write(sub: Subscription | None, restaurant: Restaurant) -> bool:
    return restaurant.is_active and effective_status(sub) in WRITE_STATUSES


def days_remaining(sub: Subscription | None) -> int | None:
    if sub is None or sub.expiry_date is None:
        return None
    delta = sub.expiry_date - utcnow()
    return max(0, -(-int(delta.total_seconds()) // 86400))  # ceil, floor at 0


def get_subscription(db: Session, restaurant_id: uuid.UUID) -> Subscription | None:
    return db.scalar(select(Subscription).where(Subscription.restaurant_id == restaurant_id))


def start_initial_subscription(db: Session, restaurant: Restaurant) -> Subscription:
    now = utcnow()
    if settings.TRIAL_DAYS > 0:
        sub = Subscription(
            restaurant_id=restaurant.id,
            status=SubscriptionStatus.trial.value,
            start_date=now,
            expiry_date=now + timedelta(days=settings.TRIAL_DAYS),
        )
    else:  # activation policy: admin must activate manually
        sub = Subscription(restaurant_id=restaurant.id, status=SubscriptionStatus.expired.value, start_date=None, expiry_date=None)
    db.add(sub)
    return sub


def _duration(plan: Plan, cycle: str, extend_days: int | None) -> int:
    if extend_days:
        return extend_days
    return plan.yearly_duration_days if cycle == BillingCycle.yearly.value else plan.monthly_duration_days


def assign_plan(db: Session, *, restaurant_id, plan_id, cycle: str, start: datetime | None, status: str, notes: str | None, actor_id, ip=None) -> Subscription:
    plan = db.get(Plan, plan_id)
    restaurant = db.get(Restaurant, restaurant_id)
    if not plan or not restaurant:
        raise not_found("Plan or restaurant")
    start = start or utcnow()
    sub = get_subscription(db, restaurant_id) or Subscription(restaurant_id=restaurant_id)
    old = {"status": sub.status, "plan_id": str(sub.plan_id) if sub.plan_id else None, "expiry": sub.expiry_date.isoformat() if sub.expiry_date else None}
    sub.plan_id = plan.id
    sub.billing_cycle = cycle
    sub.status = status
    sub.start_date = start
    sub.expiry_date = start + timedelta(days=_duration(plan, cycle, None))
    if notes:
        sub.notes = notes
    db.add(sub)
    db.flush()
    audit.log_action(db, "subscription.assigned", actor_id=actor_id, restaurant_id=restaurant_id, entity_type="subscription", entity_id=sub.id,
                     details={"old": old, "plan": plan.name, "cycle": cycle, "expiry": sub.expiry_date.isoformat()}, ip=ip)
    return sub


def renew(db: Session, *, restaurant_id, cycle: str | None, extend_days: int | None, notes: str | None, actor_id, ip=None) -> Subscription:
    sub = get_subscription(db, restaurant_id)
    if not sub or not sub.plan_id:
        raise bad_request("Assign a plan before renewing")
    plan = db.get(Plan, sub.plan_id)
    cycle = cycle or sub.billing_cycle
    now = utcnow()
    still_running = effective_status(sub, now) in WRITE_STATUSES and sub.expiry_date
    base = sub.expiry_date if still_running else now  # renew early => extend from current expiry
    sub.billing_cycle = cycle
    sub.status = SubscriptionStatus.active.value
    if not still_running:
        sub.start_date = now
    sub.expiry_date = base + timedelta(days=_duration(plan, cycle, extend_days))
    if notes:
        sub.notes = (sub.notes + "\n" if sub.notes else "") + notes
    audit.log_action(db, "subscription.renewed", actor_id=actor_id, restaurant_id=restaurant_id, entity_type="subscription", entity_id=sub.id,
                     details={"cycle": cycle, "new_expiry": sub.expiry_date.isoformat()}, ip=ip)
    return sub


def apply_action(db: Session, *, restaurant_id, action: str, extend_days: int | None, expiry_date: datetime | None, notes: str | None, actor_id, ip=None) -> Subscription:
    sub = get_subscription(db, restaurant_id)
    if not sub:
        raise not_found("Subscription")
    if action == "suspend":
        sub.status = SubscriptionStatus.suspended.value
    elif action == "cancel":
        sub.status = SubscriptionStatus.cancelled.value
    elif action == "reactivate":
        if not sub.expiry_date or sub.expiry_date <= utcnow():
            raise bad_request("Subscription has expired; renew or extend it instead")
        sub.status = SubscriptionStatus.active.value
    elif action == "extend":
        if expiry_date:
            sub.expiry_date = expiry_date
        elif extend_days:
            base = sub.expiry_date if sub.expiry_date and sub.expiry_date > utcnow() else utcnow()
            sub.expiry_date = base + timedelta(days=extend_days)
        else:
            raise bad_request("Provide extend_days or expiry_date")
        if sub.status in (SubscriptionStatus.expired.value, SubscriptionStatus.trial.value) and sub.expiry_date > utcnow():
            sub.status = SubscriptionStatus.active.value if sub.plan_id else SubscriptionStatus.trial.value
        if not sub.start_date:
            sub.start_date = utcnow()
    else:
        raise bad_request("Unknown action")
    if notes:
        sub.notes = (sub.notes + "\n" if sub.notes else "") + notes
    audit.log_action(db, f"subscription.{action}", actor_id=actor_id, restaurant_id=restaurant_id, entity_type="subscription", entity_id=sub.id,
                     details={"status": sub.status, "expiry": sub.expiry_date.isoformat() if sub.expiry_date else None}, ip=ip)
    return sub


def record_payment(db: Session, *, data, actor_id, ip=None) -> SubscriptionPayment:
    restaurant = db.get(Restaurant, data.restaurant_id)
    if not restaurant:
        raise not_found("Restaurant")
    sub = get_subscription(db, data.restaurant_id)
    pay = SubscriptionPayment(
        restaurant_id=data.restaurant_id,
        subscription_id=sub.id if sub else None,
        plan_id=data.plan_id or (sub.plan_id if sub else None),
        amount=data.amount,
        method=data.method.value,
        reference_number=data.reference_number,
        payment_date=data.payment_date,
        notes=data.notes,
    )
    if data.verify:
        pay.is_verified = True
        pay.verified_by = actor_id
        pay.verified_at = utcnow()
    db.add(pay)
    db.flush()
    audit.log_action(db, "subscription_payment.recorded", actor_id=actor_id, restaurant_id=data.restaurant_id, entity_type="subscription_payment",
                     entity_id=pay.id, details={"amount": str(data.amount), "method": data.method.value, "ref": data.reference_number, "verified": pay.is_verified}, ip=ip)
    if data.renew:
        if not pay.is_verified:
            raise bad_request("Verify the payment to renew with it")
        if sub is None or not sub.plan_id:
            if not data.plan_id:
                raise bad_request("Provide plan_id to activate a subscription")
            assign_plan(db, restaurant_id=data.restaurant_id, plan_id=data.plan_id, cycle=(data.billing_cycle or BillingCycle.monthly).value,
                        start=None, status=SubscriptionStatus.active.value, notes=None, actor_id=actor_id, ip=ip)
        else:
            if data.plan_id and data.plan_id != sub.plan_id:
                sub.plan_id = data.plan_id
            renew(db, restaurant_id=data.restaurant_id, cycle=data.billing_cycle.value if data.billing_cycle else None, extend_days=None, notes=None, actor_id=actor_id, ip=ip)
    return pay


def verify_payment(db: Session, payment_id, actor_id, ip=None) -> SubscriptionPayment:
    pay = db.get(SubscriptionPayment, payment_id)
    if not pay:
        raise not_found("Payment")
    if not pay.is_verified:
        pay.is_verified = True
        pay.verified_by = actor_id
        pay.verified_at = utcnow()
        audit.log_action(db, "subscription_payment.verified", actor_id=actor_id, restaurant_id=pay.restaurant_id, entity_type="subscription_payment", entity_id=pay.id, ip=ip)
    return pay

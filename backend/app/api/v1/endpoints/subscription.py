from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.dependencies.auth import Tenant, get_tenant
from app.models import Plan, SubscriptionPayment, SupportRequest
from app.schemas.subscription import PlanOut, SubscriptionOut, SubscriptionPaymentOut, SupportIn
from app.services import subscription_service as ss
from pydantic import BaseModel
import uuid
from datetime import datetime

router = APIRouter(tags=["subscription"])

INSTRUCTIONS = ("Contact the administrator for subscription renewal. Pay using the provided UPI ID, bank account, or cash. "
                "Your subscription will be renewed after manual verification.")


def sub_out(sub, restaurant, plan_name=None) -> SubscriptionOut:
    return SubscriptionOut(
        id=sub.id if sub else None, restaurant_id=restaurant.id, restaurant_name=restaurant.name,
        plan_id=sub.plan_id if sub else None, plan_name=plan_name or (sub.plan.name if sub and sub.plan else None),
        billing_cycle=sub.billing_cycle if sub else "monthly", status=ss.effective_status(sub), stored_status=sub.status if sub else "expired",
        start_date=sub.start_date if sub else None, expiry_date=sub.expiry_date if sub else None, days_remaining=ss.days_remaining(sub),
        allows_write=ss.allows_write(sub, restaurant), notes=None,
    )


@router.get("/subscription")
def my_subscription(t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    """Always available - even when expired or suspended - so owners can see renewal info."""
    pays = db.scalars(select(SubscriptionPayment).where(SubscriptionPayment.restaurant_id == t.id).order_by(SubscriptionPayment.payment_date.desc())).all()
    plans = db.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.monthly_price)).all()
    plan_names = {p.id: p.name for p in db.scalars(select(Plan))}
    return {
        "subscription": sub_out(t.subscription, t.restaurant),
        "payments": [
            {"id": str(p.id), "amount": f"{p.amount:.2f}", "method": p.method, "reference_number": p.reference_number, "payment_date": p.payment_date.isoformat(),
             "is_verified": p.is_verified, "plan_name": plan_names.get(p.plan_id)} for p in pays
        ],
        "available_plans": [PlanOut.model_validate(p).model_dump(mode="json") for p in plans],
        "renewal_instructions": INSTRUCTIONS,
        "payment_details": {"upi_id": settings.PAYMENT_UPI_ID, "bank_details": settings.PAYMENT_BANK_DETAILS, "contact": settings.ADMIN_CONTACT},
    }


class SupportOwnerOut(BaseModel):
    id: uuid.UUID
    subject: str
    message: str
    status: str
    created_at: datetime
    model_config = {"from_attributes": True}


@router.get("/support", response_model=list[SupportOwnerOut])
def my_support(t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    return db.scalars(select(SupportRequest).where(SupportRequest.restaurant_id == t.id).order_by(SupportRequest.created_at.desc())).all()


@router.post("/support", response_model=SupportOwnerOut, status_code=201)
def create_support(data: SupportIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    s = SupportRequest(restaurant_id=t.id, user_id=t.user.id, subject=data.subject, message=data.message)
    db.add(s)
    db.commit()
    return s

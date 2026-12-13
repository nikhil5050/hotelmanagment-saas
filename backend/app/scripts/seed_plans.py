"""Create the default Monthly / Yearly plans if no plans exist. Safe to re-run."""
from decimal import Decimal

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Plan

DEFAULTS = [
    dict(name="Monthly", description="Pay month to month", monthly_price=Decimal("999"), yearly_price=Decimal("0"), monthly_duration_days=30, yearly_duration_days=365,
         features=["Unlimited tables & orders", "GST billing & 80mm receipts", "Sales reports & CSV export"]),
    dict(name="Yearly", description="Two months free", monthly_price=Decimal("0"), yearly_price=Decimal("9999"), monthly_duration_days=30, yearly_duration_days=365,
         features=["Everything in Monthly", "2 months free", "Priority support"]),
]

if __name__ == "__main__":
    with SessionLocal() as db:
        for d in DEFAULTS:
            if not db.scalar(select(Plan.id).where(Plan.name == d["name"])):
                db.add(Plan(**d))
        db.commit()
        print("Plans ready")

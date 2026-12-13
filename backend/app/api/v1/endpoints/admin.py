import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.cookies import clear_refresh_cookie, set_refresh_cookie
from app.api.v1.endpoints.subscription import sub_out
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import bad_request, not_found, unauthorized
from app.core.security import utcnow
from app.dependencies.auth import client_ip, get_current_admin
from app.models import (
    AuditLog, Plan, Restaurant, RestaurantMembership, Subscription, SubscriptionPayment, SupportRequest, User,
)
from app.schemas.auth import LoginIn, MeOut, TokenOut, UserOut
from app.schemas.common import Message, Page
from app.schemas.subscription import (
    AdminRestaurantCreate, AdminRestaurantStatusIn, PlanIn, PlanOut, SubscriptionActionIn, SubscriptionAssignIn,
    SubscriptionOut, SubscriptionPaymentIn, SubscriptionPaymentOut, SubscriptionRenewIn, SupportAdminUpdate, SupportOut,
)
from app.services import audit, auth_service
from app.services import subscription_service as ss
from app.utils.ratelimit import limiter

router = APIRouter(prefix="/admin", tags=["admin"])
COOKIE = "rt_admin"
PATH = "/api/v1/admin/auth"


# ---------------------------------------------------------------- auth
@router.post("/auth/login", response_model=TokenOut)
def admin_login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.check(f"adminlogin:{ip}:{data.email.lower()}", 5, settings.LOGIN_RATE_WINDOW_SECONDS)
    user = auth_service.authenticate(db, data.email, data.password, admin=True)
    access, refresh = auth_service.issue_tokens(db, user, "admin")
    audit.log_action(db, "admin.login", actor_id=user.id, ip=ip)
    db.commit()
    set_refresh_cookie(response, COOKIE, refresh, PATH)
    return TokenOut(access_token=access, expires_in=settings.ACCESS_TOKEN_MINUTES * 60)


@router.post("/auth/refresh", response_model=TokenOut)
def admin_refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise unauthorized("No session")
    user, access, new_refresh = auth_service.rotate_refresh(db, raw, "admin")
    if not user.is_super_admin:
        raise unauthorized("Invalid session")
    db.commit()
    set_refresh_cookie(response, COOKIE, new_refresh, PATH)
    return TokenOut(access_token=access, expires_in=settings.ACCESS_TOKEN_MINUTES * 60)


@router.post("/auth/logout", response_model=Message)
def admin_logout(request: Request, response: Response, db: Session = Depends(get_db)):
    auth_service.revoke_refresh(db, request.cookies.get(COOKIE))
    db.commit()
    clear_refresh_cookie(response, COOKIE, PATH)
    return Message(message="Logged out")


@router.get("/me", response_model=MeOut)
def admin_me(admin: User = Depends(get_current_admin)):
    return MeOut(user=UserOut.model_validate(admin))


# ---------------------------------------------------------------- dashboard
@router.get("/dashboard")
def dashboard(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    restaurants = db.scalars(select(Restaurant)).all()
    subs = {s.restaurant_id: s for s in db.scalars(select(Subscription))}
    plans = {p.id: p for p in db.scalars(select(Plan))}
    counts = {"active": 0, "trial": 0, "expired": 0, "suspended": 0, "cancelled": 0}
    mrr = Decimal("0")
    for r in restaurants:
        st = ss.effective_status(subs.get(r.id))
        counts[st] = counts.get(st, 0) + 1
        sub = subs.get(r.id)
        if st == "active" and sub and sub.plan_id in plans:  # configured price, NOT collected revenue
            p = plans[sub.plan_id]
            mrr += p.monthly_price if sub.billing_cycle == "monthly" else (p.yearly_price / 12)
    recorded = db.scalar(select(func.coalesce(func.sum(SubscriptionPayment.amount), 0))) or 0
    verified = db.scalar(select(func.coalesce(func.sum(SubscriptionPayment.amount), 0)).where(SubscriptionPayment.is_verified.is_(True))) or 0
    return {
        "total_restaurants": len(restaurants),
        "active_restaurants": sum(1 for r in restaurants if r.is_active and ss.allows_write(subs.get(r.id), r)),
        "expired_subscriptions": counts["expired"],
        "suspended_restaurants": sum(1 for r in restaurants if not r.is_active) + counts["suspended"],
        "subscription_counts": counts,
        "monthly_recurring_value": f"{mrr:.2f}",
        "total_recorded_payments": f"{Decimal(recorded):.2f}",
        "total_verified_payments": f"{Decimal(verified):.2f}",
    }


# ---------------------------------------------------------------- restaurants
def _restaurant_row(db: Session, r: Restaurant, sub: Subscription | None, owner: User | None) -> dict:
    s = sub_out(sub, r)
    return {
        "id": str(r.id), "name": r.name, "is_active": r.is_active, "created_at": r.created_at.isoformat(),
        "owner_name": owner.full_name if owner else None, "owner_email": owner.email if owner else None, "owner_phone": owner.phone if owner else None,
        "subscription_status": s.status, "plan_name": s.plan_name, "expiry_date": s.expiry_date.isoformat() if s.expiry_date else None, "days_remaining": s.days_remaining,
    }


@router.get("/restaurants")
def list_restaurants(q: str | None = None, status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                     admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    stmt = select(Restaurant)
    if q:
        like = f"%{q.strip()}%"
        owner_ids = select(RestaurantMembership.restaurant_id).join(User, User.id == RestaurantMembership.user_id).where(or_(User.email.ilike(like), User.full_name.ilike(like), User.phone.ilike(like)))
        stmt = stmt.where(or_(Restaurant.name.ilike(like), Restaurant.id.in_(owner_ids)))
    rows = db.scalars(stmt.order_by(Restaurant.created_at.desc())).all()
    subs = {s.restaurant_id: s for s in db.scalars(select(Subscription))}
    owners = {m.restaurant_id: db.get(User, m.user_id) for m in db.scalars(select(RestaurantMembership).where(RestaurantMembership.role == "owner"))}
    data = [_restaurant_row(db, r, subs.get(r.id), owners.get(r.id)) for r in rows]
    if status:
        data = [d for d in data if d["subscription_status"] == status or (status == "inactive" and not d["is_active"])]
    total = len(data)
    return {"items": data[(page - 1) * page_size: page * page_size], "total": total, "page": page, "page_size": page_size}


@router.post("/restaurants", status_code=201)
def create_restaurant(data: AdminRestaurantCreate, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    from app.schemas.auth import _check_password
    try:
        _check_password(data.password)
    except ValueError as e:
        raise bad_request(str(e))
    user, r = auth_service.create_owner_with_restaurant(db, owner_name=data.owner_name, restaurant_name=data.restaurant_name, email=data.email, phone=data.phone, password=data.password)
    audit.log_action(db, "admin.restaurant_created", actor_id=admin.id, restaurant_id=r.id, ip=client_ip(request))
    db.commit()
    return _restaurant_row(db, r, ss.get_subscription(db, r.id), user)


@router.get("/restaurants/{restaurant_id}")
def restaurant_detail(restaurant_id: uuid.UUID, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise not_found("Restaurant")
    m = db.scalar(select(RestaurantMembership).where(RestaurantMembership.restaurant_id == r.id, RestaurantMembership.role == "owner"))
    owner = db.get(User, m.user_id) if m else None
    sub = ss.get_subscription(db, r.id)
    pays = db.scalars(select(SubscriptionPayment).where(SubscriptionPayment.restaurant_id == r.id).order_by(SubscriptionPayment.payment_date.desc())).all()
    out = _restaurant_row(db, r, sub, owner)
    out.update({
        "address": r.address, "gstin": r.gstin, "contact_number": r.contact_number, "email": r.email,
        "subscription": sub_out(sub, r).model_dump(mode="json"), "internal_notes": sub.notes if sub else None,
        "payments": [SubscriptionPaymentOut.model_validate(p).model_dump(mode="json") for p in pays],
    })
    return out


@router.patch("/restaurants/{restaurant_id}/status")
def set_restaurant_status(restaurant_id: uuid.UUID, data: AdminRestaurantStatusIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise not_found("Restaurant")
    r.is_active = data.is_active
    audit.log_action(db, "restaurant.activated" if data.is_active else "restaurant.suspended", actor_id=admin.id, restaurant_id=r.id,
                     entity_type="restaurant", entity_id=r.id, details={"reason": data.reason}, ip=client_ip(request))
    db.commit()
    return {"id": str(r.id), "is_active": r.is_active}


# ---------------------------------------------------------------- plans
@router.get("/plans", response_model=list[PlanOut])
def list_plans(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    return db.scalars(select(Plan).order_by(Plan.monthly_price)).all()


@router.post("/plans", response_model=PlanOut, status_code=201)
def create_plan(data: PlanIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    if db.scalar(select(Plan.id).where(Plan.name == data.name)):
        raise bad_request("A plan with this name already exists", "duplicate_plan")
    p = Plan(**data.model_dump())
    db.add(p)
    db.flush()
    audit.log_action(db, "plan.created", actor_id=admin.id, entity_type="plan", entity_id=p.id, details={"name": p.name}, ip=client_ip(request))
    db.commit()
    return p


@router.put("/plans/{plan_id}", response_model=PlanOut)
def update_plan(plan_id: uuid.UUID, data: PlanIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    p = db.get(Plan, plan_id)
    if not p:
        raise not_found("Plan")
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    audit.log_action(db, "plan.updated", actor_id=admin.id, entity_type="plan", entity_id=p.id, details=data.model_dump(mode="json"), ip=client_ip(request))
    db.commit()
    return p


# ---------------------------------------------------------------- subscriptions
@router.get("/subscriptions")
def list_subscriptions(status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                       admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.execute(select(Subscription, Restaurant).join(Restaurant, Restaurant.id == Subscription.restaurant_id).order_by(Subscription.created_at.desc())).all()
    items = [sub_out(s, r).model_dump(mode="json") for s, r in rows]
    for it, (s, _r) in zip(items, rows):
        it["notes"] = s.notes
    if status:
        items = [i for i in items if i["status"] == status]
    return {"items": items[(page - 1) * page_size: page * page_size], "total": len(items), "page": page, "page_size": page_size}


@router.post("/subscriptions", response_model=SubscriptionOut, status_code=201)
def assign_subscription(data: SubscriptionAssignIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    sub = ss.assign_plan(db, restaurant_id=data.restaurant_id, plan_id=data.plan_id, cycle=data.billing_cycle.value, start=data.start_date,
                         status=data.status.value, notes=data.notes, actor_id=admin.id, ip=client_ip(request))
    db.commit()
    return sub_out(sub, db.get(Restaurant, data.restaurant_id))


def _sub_or_404(db: Session, sub_id) -> Subscription:
    sub = db.get(Subscription, sub_id)
    if not sub:
        raise not_found("Subscription")
    return sub


@router.post("/subscriptions/{subscription_id}/renew", response_model=SubscriptionOut)
def renew_subscription(subscription_id: uuid.UUID, data: SubscriptionRenewIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    sub = _sub_or_404(db, subscription_id)
    ss.renew(db, restaurant_id=sub.restaurant_id, cycle=data.billing_cycle.value if data.billing_cycle else None, extend_days=data.extend_days,
             notes=data.notes, actor_id=admin.id, ip=client_ip(request))
    db.commit()
    return sub_out(sub, db.get(Restaurant, sub.restaurant_id))


@router.post("/subscriptions/{subscription_id}/action", response_model=SubscriptionOut)
def subscription_action(subscription_id: uuid.UUID, data: SubscriptionActionIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    sub = _sub_or_404(db, subscription_id)
    ss.apply_action(db, restaurant_id=sub.restaurant_id, action=data.action, extend_days=data.extend_days, expiry_date=data.expiry_date,
                    notes=data.notes, actor_id=admin.id, ip=client_ip(request))
    db.commit()
    return sub_out(sub, db.get(Restaurant, sub.restaurant_id))


# ---------------------------------------------------------------- manual subscription payments
def _pay_out(db: Session, p: SubscriptionPayment) -> SubscriptionPaymentOut:
    out = SubscriptionPaymentOut.model_validate(p)
    r = db.get(Restaurant, p.restaurant_id)
    out.restaurant_name = r.name if r else None
    out.plan_name = db.get(Plan, p.plan_id).name if p.plan_id else None
    out.verified_by_name = db.get(User, p.verified_by).full_name if p.verified_by else None
    return out


@router.get("/subscription-payments", response_model=Page[SubscriptionPaymentOut])
def list_payments(restaurant_id: uuid.UUID | None = None, verified: bool | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                  admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    cond = []
    if restaurant_id:
        cond.append(SubscriptionPayment.restaurant_id == restaurant_id)
    if verified is not None:
        cond.append(SubscriptionPayment.is_verified.is_(verified))
    total = db.scalar(select(func.count()).select_from(SubscriptionPayment).where(*cond)) or 0
    rows = db.scalars(select(SubscriptionPayment).where(*cond).order_by(SubscriptionPayment.payment_date.desc(), SubscriptionPayment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[_pay_out(db, p) for p in rows], total=total, page=page, page_size=page_size)


@router.post("/subscription-payments", response_model=SubscriptionPaymentOut, status_code=201)
def record_payment(data: SubscriptionPaymentIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    pay = ss.record_payment(db, data=data, actor_id=admin.id, ip=client_ip(request))
    db.commit()
    return _pay_out(db, pay)


@router.post("/subscription-payments/{payment_id}/verify", response_model=SubscriptionPaymentOut)
def verify_payment(payment_id: uuid.UUID, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    pay = ss.verify_payment(db, payment_id, admin.id, ip=client_ip(request))
    db.commit()
    return _pay_out(db, pay)


# ---------------------------------------------------------------- support + audit logs
@router.get("/support", response_model=Page[SupportOut])
def list_support(status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    cond = [SupportRequest.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(SupportRequest).where(*cond)) or 0
    rows = db.scalars(select(SupportRequest).where(*cond).order_by(SupportRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for s in rows:
        o = SupportOut.model_validate(s)
        r = db.get(Restaurant, s.restaurant_id)
        o.restaurant_name = r.name if r else None
        items.append(o)
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.patch("/support/{request_id}", response_model=SupportOut)
def update_support(request_id: uuid.UUID, data: SupportAdminUpdate, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    s = db.get(SupportRequest, request_id)
    if not s:
        raise not_found("Support request")
    if data.status:
        if data.status not in ("open", "in_progress", "resolved", "closed"):
            raise bad_request("Invalid status")
        s.status = data.status
    if data.admin_notes is not None:
        s.admin_notes = data.admin_notes
    db.commit()
    return s


@router.get("/audit-logs")
def audit_logs(action: str | None = None, restaurant_id: uuid.UUID | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
               admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    cond = []
    if action:
        cond.append(AuditLog.action.ilike(f"{action}%"))
    if restaurant_id:
        cond.append(AuditLog.restaurant_id == restaurant_id)
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*cond)) or 0
    rows = db.scalars(select(AuditLog).where(*cond).order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "page_size": page_size, "items": [
        {"id": str(a.id), "action": a.action, "actor_user_id": str(a.actor_user_id) if a.actor_user_id else None, "restaurant_id": str(a.restaurant_id) if a.restaurant_id else None,
         "entity_type": a.entity_type, "entity_id": a.entity_id, "details": a.details, "ip": a.ip_address, "created_at": a.created_at.isoformat()} for a in rows]}

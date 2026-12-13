import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.v1.cookies import clear_refresh_cookie, set_refresh_cookie
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import bad_request, unauthorized
from app.core.security import hash_password, verify_password
from app.dependencies.auth import Tenant, client_ip, get_current_owner_user, get_tenant
from app.models import RestaurantMembership, User
from app.schemas.auth import (
    ChangePasswordIn, ForgotPasswordIn, LoginIn, MeOut, ProfileUpdateIn, RegisterIn, ResetPasswordIn, TokenOut, UserOut,
)
from app.schemas.common import Message
from app.services import audit, auth_service, email_service, subscription_service
from app.utils.ratelimit import limiter

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("app.auth")
COOKIE = "rt_owner"
PATH = "/api/v1/auth"


def _token_out(access: str) -> TokenOut:
    return TokenOut(access_token=access, expires_in=settings.ACCESS_TOKEN_MINUTES * 60)


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    limiter.check(f"register:{client_ip(request)}", 10, 3600)
    user, restaurant = auth_service.create_owner_with_restaurant(
        db, owner_name=data.owner_name, restaurant_name=data.restaurant_name, email=data.email, phone=data.phone, password=data.password)
    access, refresh = auth_service.issue_tokens(db, user, "owner")
    db.commit()
    set_refresh_cookie(response, COOKIE, refresh, PATH)
    return _token_out(access)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    limiter.check(f"login:{client_ip(request)}:{data.email.lower()}", settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_WINDOW_SECONDS)
    user = auth_service.authenticate(db, data.email, data.password, admin=False)
    access, refresh = auth_service.issue_tokens(db, user, "owner")
    db.commit()
    set_refresh_cookie(response, COOKIE, refresh, PATH)
    return _token_out(access)


@router.post("/refresh", response_model=TokenOut)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise unauthorized("No session")
    limiter.check(f"refresh:{client_ip(request)}", 120, 300)
    user, access, new_refresh = auth_service.rotate_refresh(db, raw, "owner")
    db.commit()
    set_refresh_cookie(response, COOKIE, new_refresh, PATH)
    return _token_out(access)


@router.post("/logout", response_model=Message)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    auth_service.revoke_refresh(db, request.cookies.get(COOKIE))
    db.commit()
    clear_refresh_cookie(response, COOKIE, PATH)
    return Message(message="Logged out")


@router.post("/forgot-password", response_model=Message)
def forgot_password(data: ForgotPasswordIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    limiter.check(f"forgot:{client_ip(request)}", 5, 3600)
    user = auth_service.get_user_by_email(db, data.email)
    if user and user.is_active and not user.is_super_admin:
        token = auth_service.create_reset_token(db, user)
        db.commit()
        link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
        if email_service.smtp_configured():
            background.add_task(email_service.send_password_reset, user.email, user.full_name, link)
        elif not settings.is_production:
            log.warning("SMTP not configured. DEV password reset link: %s", link)
        else:
            log.error("SMTP not configured - cannot send password reset email")
    # identical response whether or not the email exists (prevents account enumeration)
    return Message(message="If that email is registered, a reset link has been sent.")


@router.post("/reset-password", response_model=Message)
def reset_password(data: ResetPasswordIn, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"reset:{client_ip(request)}", 10, 3600)
    auth_service.reset_password(db, data.token, data.new_password)
    db.commit()
    return Message(message="Password updated. Please sign in.")


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_owner_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from app.models import Restaurant
    m = db.scalar(select(RestaurantMembership).where(RestaurantMembership.user_id == user.id, RestaurantMembership.is_active.is_(True)))
    out = MeOut(user=UserOut.model_validate(user))
    if m:
        r = db.get(Restaurant, m.restaurant_id)
        sub = subscription_service.get_subscription(db, r.id)
        out.restaurant_id, out.restaurant_name, out.role, out.restaurant_active = r.id, r.name, m.role, r.is_active
        out.subscription_status = subscription_service.effective_status(sub)
        out.subscription_allows_write = subscription_service.allows_write(sub, r)
        out.expiry_date = sub.expiry_date.isoformat() if sub and sub.expiry_date else None
    return out


@router.put("/me", response_model=UserOut)
def update_profile(data: ProfileUpdateIn, user: User = Depends(get_current_owner_user), db: Session = Depends(get_db)):
    if data.full_name is not None:
        user.full_name = data.full_name.strip()
    if data.phone is not None:
        user.phone = data.phone
    db.commit()
    return user


@router.post("/change-password", response_model=Message)
def change_password(data: ChangePasswordIn, request: Request, response: Response, user: User = Depends(get_current_owner_user), db: Session = Depends(get_db)):
    limiter.check(f"chpw:{user.id}", 10, 3600)
    if not verify_password(data.current_password, user.password_hash):
        raise bad_request("Current password is incorrect", "wrong_password")
    user.password_hash = hash_password(data.new_password)
    auth_service.revoke_all_for_user(db, user.id)
    access, refresh_token = auth_service.issue_tokens(db, user, "owner")  # keep this device signed in
    audit.log_action(db, "auth.password_changed", actor_id=user.id, ip=client_ip(request))
    db.commit()
    set_refresh_cookie(response, COOKIE, refresh_token, PATH)
    return Message(message="Password changed")

import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import forbidden, subscription_required, unauthorized
from app.core.security import decode_access_token
from app.models import Restaurant, RestaurantMembership, RestaurantSettings, Subscription, User
from app.services import subscription_service

bearer = HTTPBearer(auto_error=False)


def _user_from_token(creds: HTTPAuthorizationCredentials | None, db: Session, audience: str) -> User:
    if creds is None:
        raise unauthorized()
    try:
        payload = decode_access_token(creds.credentials, audience)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise unauthorized("Invalid or expired token")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized()
    return user


def get_current_owner_user(creds=Depends(bearer), db: Session = Depends(get_db)) -> User:
    user = _user_from_token(creds, db, "owner")
    if user.is_super_admin:
        raise forbidden("Use the admin application")
    return user


def get_current_admin(creds=Depends(bearer), db: Session = Depends(get_db)) -> User:
    user = _user_from_token(creds, db, "admin")
    if not user.is_super_admin:  # re-checked in DB on every call, never trusted from the token alone
        raise forbidden("Super admin access required")
    return user


@dataclass
class Tenant:
    """Everything derived from the authenticated user's membership.
    A restaurant_id sent by the client is NEVER used for authorization."""

    user: User | None  # None for guest (QR) requests - there is no logged-in staff member
    restaurant: Restaurant
    settings: RestaurantSettings
    subscription: Subscription | None

    @property
    def id(self) -> uuid.UUID:
        return self.restaurant.id


def get_tenant(request: Request, user: User = Depends(get_current_owner_user), db: Session = Depends(get_db)) -> Tenant:
    m = db.scalar(select(RestaurantMembership).where(RestaurantMembership.user_id == user.id, RestaurantMembership.is_active.is_(True)))
    if m is None:
        raise forbidden("No restaurant is linked to this account")
    restaurant = db.get(Restaurant, m.restaurant_id)
    st = db.scalar(select(RestaurantSettings).where(RestaurantSettings.restaurant_id == restaurant.id))
    sub = subscription_service.get_subscription(db, restaurant.id)
    request.state.restaurant_id = restaurant.id
    return Tenant(user=user, restaurant=restaurant, settings=st, subscription=sub)


def require_active_subscription(t: Tenant = Depends(get_tenant)) -> Tenant:
    """For endpoints that create orders / bills. Reads stay open after expiry."""
    if not t.restaurant.is_active:
        raise subscription_required("This restaurant account is suspended. Contact the administrator.")
    status = subscription_service.effective_status(t.subscription)
    if status not in subscription_service.WRITE_STATUSES:
        raise subscription_required(
            f"Your subscription is {status}. Contact the administrator for renewal; "
            "your data and history remain available."
        )
    return t


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None

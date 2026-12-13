import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, bad_request, conflict, forbidden, unauthorized
from app.core.security import (
    DUMMY_HASH, create_access_token, hash_password, hash_token, new_opaque_token, utcnow, verify_password,
)
from app.models import (
    PasswordResetToken, RefreshToken, Restaurant, RestaurantMembership, RestaurantSettings, User,
)
from app.services import audit, subscription_service


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower().strip()))


def create_owner_with_restaurant(db: Session, *, owner_name, restaurant_name, email, phone, password) -> tuple[User, Restaurant]:
    """Steps 1-6 of the registration flow in ONE transaction (caller commits)."""
    if get_user_by_email(db, email):
        raise conflict("An account with this email already exists", "email_taken")
    user = User(email=email.lower().strip(), full_name=owner_name.strip(), phone=phone, password_hash=hash_password(password))
    db.add(user)
    restaurant = Restaurant(name=restaurant_name.strip(), contact_number=phone, email=email.lower().strip())
    db.add(restaurant)
    db.flush()
    db.add(RestaurantMembership(user_id=user.id, restaurant_id=restaurant.id, role="owner"))
    db.add(RestaurantSettings(restaurant_id=restaurant.id))
    subscription_service.start_initial_subscription(db, restaurant)
    audit.log_action(db, "restaurant.registered", actor_id=user.id, restaurant_id=restaurant.id, entity_type="restaurant", entity_id=restaurant.id)
    return user, restaurant


def authenticate(db: Session, email: str, password: str, *, admin: bool) -> User:
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, DUMMY_HASH)  # constant-ish time
        raise unauthorized("Invalid email or password")
    if not verify_password(password, user.password_hash):
        raise unauthorized("Invalid email or password")
    if not user.is_active:
        raise forbidden("This account is disabled")
    if admin and not user.is_super_admin:
        raise unauthorized("Invalid email or password")  # same message: don't reveal who is an admin
    if not admin and user.is_super_admin:
        raise unauthorized("Invalid email or password")
    user.last_login_at = utcnow()
    return user


def issue_tokens(db: Session, user: User, audience: str, family_id: uuid.UUID | None = None) -> tuple[str, str]:
    refresh = new_opaque_token()
    now = utcnow()
    db.add(RefreshToken(
        user_id=user.id, family_id=family_id or uuid.uuid4(), audience=audience,
        token_hash=hash_token(refresh), expires_at=now + timedelta(days=settings.REFRESH_TOKEN_DAYS), created_at=now,
    ))
    return create_access_token(str(user.id), audience), refresh


def rotate_refresh(db: Session, raw_token: str, audience: str) -> tuple[User, str, str]:
    """Refresh-token rotation with reuse detection.
    Presenting an already-used token revokes the whole family (token theft signal)."""
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)).with_for_update())
    if row is None or row.audience != audience:
        raise unauthorized("Invalid session")
    now = utcnow()
    if row.revoked_at is not None:
        db.execute(update(RefreshToken).where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
        db.commit()
        raise unauthorized("Session expired, please sign in again")
    if row.expires_at <= now:
        raise unauthorized("Session expired, please sign in again")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise unauthorized("Invalid session")
    row.revoked_at = now
    access, new_refresh = issue_tokens(db, user, audience, family_id=row.family_id)
    return user, access, new_refresh


def revoke_refresh(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)))
    if row and row.revoked_at is None:
        db.execute(update(RefreshToken).where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def revoke_all_for_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow()))


def create_reset_token(db: Session, user: User) -> str:
    raw = new_opaque_token()
    db.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(raw), expires_at=utcnow() + timedelta(minutes=settings.PASSWORD_RESET_MINUTES)))
    return raw


def reset_password(db: Session, raw: str, new_password: str) -> None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw)).with_for_update())
    if row is None or row.used_at is not None or row.expires_at <= utcnow():
        raise bad_request("Reset link is invalid or has expired", "invalid_reset_token")
    user = db.get(User, row.user_id)
    user.password_hash = hash_password(new_password)
    row.used_at = utcnow()
    revoke_all_for_user(db, user.id)  # force re-login everywhere
    audit.log_action(db, "auth.password_reset", actor_id=user.id)

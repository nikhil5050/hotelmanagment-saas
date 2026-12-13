import re
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.common import ORM


def _check_password(v: str) -> str:
    if len(v) < 8 or len(v) > 72:
        raise ValueError("Password must be 8-72 characters")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must contain letters and numbers")
    return v


class RegisterIn(BaseModel):
    owner_name: str = Field(min_length=2, max_length=150)
    restaurant_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    password: str
    confirm_password: str

    _pw = field_validator("password")(_check_password)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        if not re.fullmatch(r"[+\d][\d\s-]{6,19}", v):
            raise ValueError("Invalid phone number")
        return v

    @model_validator(mode="after")
    def _match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str
    _pw = field_validator("new_password")(_check_password)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str
    _pw = field_validator("new_password")(_check_password)


class ProfileUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=20)


class UserOut(ORM):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    is_super_admin: bool


class MeOut(BaseModel):
    user: UserOut
    restaurant_id: uuid.UUID | None = None
    restaurant_name: str | None = None
    role: str | None = None
    restaurant_active: bool | None = None
    subscription_status: str | None = None
    subscription_allows_write: bool | None = None
    expiry_date: str | None = None

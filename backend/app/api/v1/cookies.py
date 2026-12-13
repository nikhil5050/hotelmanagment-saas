from fastapi import Response

from app.core.config import settings


def set_refresh_cookie(response: Response, name: str, value: str, path: str) -> None:
    response.set_cookie(
        name, value, max_age=settings.REFRESH_TOKEN_DAYS * 86400, httponly=True,
        secure=settings.is_production, samesite="lax", path=path, domain=settings.COOKIE_DOMAIN or None,
    )


def clear_refresh_cookie(response: Response, name: str, path: str) -> None:
    response.delete_cookie(name, path=path, domain=settings.COOKIE_DOMAIN or None)

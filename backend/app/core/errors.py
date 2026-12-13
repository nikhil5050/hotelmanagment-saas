from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


def not_found(what: str = "Resource") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, f"{what} not found", "not_found")


def conflict(detail: str, code: str = "conflict") -> AppError:
    return AppError(status.HTTP_409_CONFLICT, detail, code)


def bad_request(detail: str, code: str = "bad_request") -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, detail, code)


def forbidden(detail: str = "Not allowed", code: str = "forbidden") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, detail, code)


def unauthorized(detail: str = "Not authenticated") -> AppError:
    return AppError(status.HTTP_401_UNAUTHORIZED, detail, "unauthorized")


def subscription_required(detail: str) -> AppError:
    return AppError(status.HTTP_402_PAYMENT_REQUIRED, detail, "subscription_inactive")

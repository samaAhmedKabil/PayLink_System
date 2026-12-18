import hmac
from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader
from app.core.config import settings

_admin_header = APIKeyHeader(name="X-API-Key", scheme_name="PayLinkAdminOrSupportKey", auto_error=False)
_callback_header = APIKeyHeader(name="X-Callback-Secret", scheme_name="BillerCallbackSecret", auto_error=False)


def _check_key(provided: str | None, expected: str, label: str) -> None:
    if not settings.require_api_keys and settings.environment == "development":
        return
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Valid {label} API key required")


def require_admin(x_api_key: str | None = Depends(_admin_header)) -> None:
    _check_key(x_api_key, settings.admin_api_key, "administrator")


def require_support(x_api_key: str | None = Depends(_admin_header)) -> None:
    _check_key(x_api_key, settings.support_api_key, "support")


def require_callback_secret(x_callback_secret: str | None = Depends(_callback_header)) -> None:
    _check_key(x_callback_secret, settings.callback_shared_secret, "callback")

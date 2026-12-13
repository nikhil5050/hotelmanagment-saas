import hashlib
import hmac
import time
import uuid

from app.core.config import settings


def auth_parameters() -> dict:
    """Signed parameters for ImageKit client-side upload. The PRIVATE key never leaves the server."""
    token = uuid.uuid4().hex
    expire = int(time.time()) + 600
    signature = hmac.new(settings.IMAGEKIT_PRIVATE_KEY.encode(), f"{token}{expire}".encode(), hashlib.sha1).hexdigest()
    return {
        "token": token, "expire": expire, "signature": signature,
        "publicKey": settings.IMAGEKIT_PUBLIC_KEY, "urlEndpoint": settings.IMAGEKIT_URL_ENDPOINT,
        "maxBytes": settings.MAX_UPLOAD_BYTES, "allowedTypes": ["image/jpeg", "image/png", "image/webp"],
    }

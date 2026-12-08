import os
import time

import jwt
from fastapi import Request

from .errors import Unauthorized

SECRET = os.environ.get("JWT_SECRET", "superSecret")
SIXTY_DAYS = 60 * 24 * 3600


def token_for(user_id: int) -> str:
    now = int(time.time())
    return jwt.encode({"user": {"id": user_id}, "iat": now, "exp": now + SIXTY_DAYS},
                      SECRET, algorithm="HS256")


def _raw_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if not header:
        return None
    parts = header.split(" ")
    if parts[0] in ("Token", "Bearer"):
        return parts[1] if len(parts) > 1 else ""
    return None


def _decode(token: str) -> int:
    try:
        return jwt.decode(token, SECRET, algorithms=["HS256"])["user"]["id"]
    except (jwt.PyJWTError, KeyError, TypeError) as e:
        raise Unauthorized() from e


def required(request: Request) -> int:
    token = _raw_token(request)
    if not token:
        raise Unauthorized()
    return _decode(token)


def optional(request: Request) -> int | None:
    token = _raw_token(request)
    # express-jwt still rejects a token that is present but invalid
    return _decode(token) if token else None

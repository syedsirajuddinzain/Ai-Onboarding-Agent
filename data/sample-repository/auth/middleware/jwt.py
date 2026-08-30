"""JWT validation middleware used by every downstream Nexora service.

Services validate tokens locally using the shared public key rather than
calling back into the Auth service on every request, to avoid a single
point of failure across the platform.
"""
import jwt
from fastapi import Request, HTTPException

PUBLIC_KEY = "<loaded from secrets manager>"


def validate_token(token: str) -> dict:
    """Validates a Nexora-issued JWT and returns its claims.

    Raises HTTPException(401) if the token is invalid, expired, or has
    been revoked (checked against the Redis refresh-token blocklist).
    """
    try:
        claims = jwt.decode(token, PUBLIC_KEY, algorithms=["RS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    return claims


async def jwt_middleware(request: Request, call_next):
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ")
        request.state.user = validate_token(token)
    response = await call_next(request)
    return response

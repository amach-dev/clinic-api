import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
import time
from threading import Lock
import jwt
from jwt import InvalidTokenError
from dotenv import load_dotenv
from pwdlib import PasswordHash
import hashlib
import secrets

# Load environment variables
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


# Password Hashing
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    return password_hash.verify(
        plain_password,
        hashed_password
    )


# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is not configured")


ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

if ALGORITHM != "HS256":
    raise RuntimeError("Unsupported JWT algorithm")


ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise RuntimeError("JWT expiration must be positive")


REFRESH_TOKEN_EXPIRE_DAYS = int(
    os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
)

SESSION_MAX_AGE_DAYS = int(
    os.getenv("SESSION_MAX_AGE_DAYS", "30")
)

if REFRESH_TOKEN_EXPIRE_DAYS <= 0:
    raise RuntimeError("Refresh token expiration must be positive")

if SESSION_MAX_AGE_DAYS <= 0:
    raise RuntimeError("Session maximum age must be positive")

ACCESS_TOKEN_EXPIRE_SECONDS = ACCESS_TOKEN_EXPIRE_MINUTES * 60

# Create Access Token
def create_access_token(
    subject: int | str,
    expires_delta: timedelta | None = None
) -> str:

    now = datetime.now(timezone.utc)

    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# Verify Access Token
def decode_access_token(token: str) -> dict | None:

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={
                "require": ["exp", "sub"]
            }
        )

        return payload

    except InvalidTokenError:
        return None
    
    
# Generate an opaque Refresh Token
def create_refresh_token() -> str:
    return secrets.token_urlsafe(64)


# Store only the SHA-256 hash of the Refresh Token
def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()
    
    
    

# WebSocket Ticket Configuration
WEBSOCKET_TICKET_EXPIRE_SECONDS = int(
    os.getenv("WEBSOCKET_TICKET_EXPIRE_SECONDS", "30")
)

if not 1 <= WEBSOCKET_TICKET_EXPIRE_SECONDS <= 120:
    raise RuntimeError(
        "WebSocket ticket expiration must be between 1 and 120 seconds"
    )


# Create a short-lived WebSocket Ticket
def create_websocket_ticket(subject: int | str) -> str:
    now = datetime.now(timezone.utc)

    expire = now + timedelta(
        seconds=WEBSOCKET_TICKET_EXPIRE_SECONDS
    )

    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        "jti": secrets.token_urlsafe(24),
        "token_use": "websocket",
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


# Verify WebSocket Ticket
def decode_websocket_ticket(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={
                "require": [
                    "exp",
                    "iat",
                    "sub",
                    "jti",
                    "token_use",
                ]
            },
        )

        if payload.get("token_use") != "websocket":
            return None

        return payload

    except InvalidTokenError:
        return None
    
    
# Prevent WebSocket ticket reuse within this process
_consumed_websocket_tickets: dict[str, int] = {}
_websocket_ticket_lock = Lock()


def consume_websocket_ticket(payload: dict) -> bool:
    jti = payload.get("jti")
    exp = payload.get("exp")

    if not isinstance(jti, str):
        return False

    if not isinstance(exp, (int, float)):
        return False

    now = int(time.time())

    if exp <= now:
        return False

    with _websocket_ticket_lock:
        # Remove expired tickets
        expired = [
            ticket_id
            for ticket_id, expiry in _consumed_websocket_tickets.items()
            if expiry <= now
        ]

        for ticket_id in expired:
            _consumed_websocket_tickets.pop(ticket_id, None)

        # Reject reused tickets
        if jti in _consumed_websocket_tickets:
            return False

        _consumed_websocket_tickets[jti] = int(exp)

    return True
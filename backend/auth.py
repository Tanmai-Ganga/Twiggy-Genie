
import os
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import SessionLocal, User


SECRET_KEY = os.getenv(
    "TWIGGY_SECRET_KEY",
    "local-development-key-change-before-deployment"
)

bearer_scheme = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000
    ).hex()

    return f"{salt}${password_hash}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, original_hash = stored_hash.split("$", 1)

        new_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            200000
        ).hex()

        return hmac.compare_digest(new_hash, original_hash)

    except (ValueError, AttributeError):
        return False


def create_access_token(user_id: str) -> str:
    expires = (
        datetime.now(timezone.utc) + timedelta(days=7)
    ).timestamp()

    payload = f"{user_id}|{int(expires)}"

    signature = hmac.new(
        SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return (
        secrets.token_urlsafe(8)
        + "."
        + payload.encode().hex()
        + "."
        + signature
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="A valid Bearer token is required."
        )

    token = credentials.credentials

    try:
        random_part, encoded_payload, supplied_signature = token.split(".")

        payload = bytes.fromhex(encoded_payload).decode("utf-8")
        user_id, expiry = payload.rsplit("|", 1)

        expected_signature = hmac.new(
            SECRET_KEY.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            supplied_signature,
            expected_signature
        ):
            raise ValueError("Invalid signature")

        if datetime.now(timezone.utc).timestamp() > int(expiry):
            raise HTTPException(
                status_code=401,
                detail="Token expired."
            )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or malformed Bearer token."
        )

    user = db.get(User, user_id)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found."
        )

    return user

"""Per-device bearer tokens. Only a hash is stored, so backups hold no usable credentials."""

import hashlib
import secrets
import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from flashcards.db.models import Device
from flashcards.timeutil import now_timestamp

_bearer = HTTPBearer(auto_error=False)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_device(db: Session, name: str) -> tuple[Device, str]:
    token = secrets.token_urlsafe(32)
    device = Device(
        id=str(uuid.uuid4()),
        name=name,
        token_sha256=hash_token(token),
        created_at=now_timestamp(),
    )
    db.add(device)
    return device, token


def get_db(request: Request) -> Iterator[Session]:
    factory: sessionmaker[Session] = request.app.state.session_factory
    with factory() as session:
        yield session


def get_device(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> Device:
    device = None
    if credentials is not None:
        device = db.scalar(
            select(Device).where(Device.token_sha256 == hash_token(credentials.credentials))
        )
    if device is None or device.revoked_at is not None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or revoked device token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return device

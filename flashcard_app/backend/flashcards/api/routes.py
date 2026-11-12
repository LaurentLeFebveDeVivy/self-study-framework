"""The whole HTTP API. All study data flows through /sync (design doc 0001, section 5)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, sessionmaker

from flashcards.auth import get_device
from flashcards.change_requests import export_change_requests
from flashcards.config import Settings
from flashcards.db.models import Device
from flashcards.db.session import IMMEDIATE
from flashcards.decks.ingest import ingest_if_changed
from flashcards.sync import service
from flashcards.sync.schemas import (
    MAX_BATCH_SIZE,
    MAX_PROTOCOL_VERSION,
    MIN_PROTOCOL_VERSION,
    DeviceResponse,
    HealthResponse,
    SyncRequest,
    SyncResponse,
)

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


@router.get("/health")
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        min_protocol_version=MIN_PROTOCOL_VERSION,
        max_protocol_version=MAX_PROTOCOL_VERSION,
    )


@router.get("/device")
def device(current: Annotated[Device, Depends(get_device)]) -> DeviceResponse:
    return DeviceResponse(id=current.id, name=current.name)


@router.post("/sync")
def sync(
    body: SyncRequest,
    request: Request,
    current: Annotated[Device, Depends(get_device)],
) -> SyncResponse:
    if not MIN_PROTOCOL_VERSION <= body.protocol_version <= MAX_PROTOCOL_VERSION:
        raise HTTPException(
            status.HTTP_426_UPGRADE_REQUIRED,
            f"Protocol version {body.protocol_version} is not supported",
        )
    if len(body.changes) > MAX_BATCH_SIZE:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"A batch holds at most {MAX_BATCH_SIZE} changes",
        )

    settings: Settings = request.app.state.settings
    factory: sessionmaker[Session] = request.app.state.session_factory
    with factory() as db, db.begin():
        # BEGIN IMMEDIATE takes the write lock up front. With a single writer, commit
        # order equals server_seq order, which the pull cursor relies on.
        db.connection(execution_options=IMMEDIATE)
        # Picking up deck changes here means a new card never needs a manual step.
        deck_errors = ingest_if_changed(db, settings.decks_dir).errors
        response = service.exchange(db, current.id, body, deck_errors)

    try:
        export_change_requests(factory, settings.change_requests_file)
    except OSError:
        # The requests are safe in the database, and the next sync exports them.
        logger.exception("Could not write %s", settings.change_requests_file)
    return response

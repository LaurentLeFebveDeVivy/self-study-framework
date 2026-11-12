"""Wire format of POST /api/v1/sync (design doc 0001, section 5)."""

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

MIN_PROTOCOL_VERSION = 1
MAX_PROTOCOL_VERSION = 1
MAX_BATCH_SIZE = 500
PAGE_SIZE = 500

PushedTable = Literal["reviews", "card_flags", "change_requests"]
PulledTable = Literal["cards", "reviews", "card_flags"]


class Change(BaseModel):
    change_id: uuid.UUID
    table: PushedTable
    record_id: str = Field(min_length=1, max_length=200)
    updated_at: str
    deleted_at: str | None = None
    fields: dict[str, Any]


class SyncRequest(BaseModel):
    protocol_version: int
    epoch: str | None
    cursor: int = Field(ge=0)
    changes: list[Change]


class PulledRecord(BaseModel):
    table: PulledTable
    record_id: str
    server_seq: int
    updated_at: str
    deleted_at: str | None
    fields: dict[str, Any]


class ChangeResult(BaseModel):
    change_id: str
    status: Literal["applied", "superseded", "rejected"]
    server_seq: int | None = None
    record: PulledRecord | None = None
    error: str | None = None


class SyncResponse(BaseModel):
    epoch: str
    results: list[ChangeResult]
    changes: list[PulledRecord]
    next_cursor: int
    has_more: bool
    deck_errors: list[str]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    min_protocol_version: int
    max_protocol_version: int


class DeviceResponse(BaseModel):
    id: str
    name: str


class ReviewFields(BaseModel):
    card_id: str = Field(min_length=1, max_length=200)
    rating: int = Field(ge=1, le=4)
    reviewed_at: str
    duration_ms: int | None = Field(default=None, ge=0, le=24 * 60 * 60 * 1000)


class CardFlagFields(BaseModel):
    suspended: bool


class ChangeRequestFields(BaseModel):
    card_id: str = Field(min_length=1, max_length=200)
    request: str = Field(min_length=1, max_length=5000)
    created_at: str

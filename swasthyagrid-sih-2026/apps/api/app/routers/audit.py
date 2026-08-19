"""Audit trail. Read-only by design -- there is no write or delete endpoint."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditEvent, User
from app.schemas import AuditEventOut
from app.security import current_user

router = APIRouter(tags=["audit"])


@router.get("/audit", response_model=list[AuditEventOut])
def list_audit(
    hospital_id: str | None = Query(None),
    action: str | None = Query(None),
    since: datetime | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(current_user),
) -> list[AuditEventOut]:
    stmt = select(AuditEvent)
    if hospital_id:
        stmt = stmt.where(AuditEvent.hospital_id == hospital_id)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if since:
        stmt = stmt.where(AuditEvent.timestamp >= since)

    rows = db.scalars(stmt.order_by(AuditEvent.timestamp.desc(), AuditEvent.id.desc()).limit(limit))
    return [
        AuditEventOut(
            id=e.id,
            hospital_id=e.hospital_id,
            actor=e.actor,
            actor_role=e.actor_role,
            action=e.action,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            before_state=e.before_state,
            after_state=e.after_state,
            timestamp=e.timestamp,
        )
        for e in rows
    ]

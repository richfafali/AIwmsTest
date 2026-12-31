"""Read-only audit API. Role and exact grant are checked by the API boundary."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.audit_event import AuditEvent
from ..schemas.common import ok

router = APIRouter()


@router.get("")
def list_audit_events(before_id: int = Query(None, ge=1),
                      size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    query = db.query(AuditEvent)
    if before_id is not None:
        query = query.filter(AuditEvent.id < before_id)
    rows = query.order_by(AuditEvent.id.desc()).limit(size).all()
    items = [{"id": row.id, "actor_id": row.actor_id,
                           "action": row.action, "resource_id": row.resource_id,
                           "result": row.result, "trace_id": row.trace_id,
                           "created_at": row.created_at.isoformat() if row.created_at else None}
                          for row in rows]
    db.commit()  # Audit read access without logging the returned records.
    return ok({"items": items})

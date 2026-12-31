"""Attach a fixed, server-derived audit fact to each authorized request commit.

The fact and business writes share the same transaction. This covers ORM and
bulk writes committed by the request's Session, not detached background sessions
or offline tools. Those paths must supply their own trusted context.
"""
import re
from sqlalchemy import event
from sqlalchemy.orm import Session
from ..models.audit_event import AuditEvent
from .errors import trace_id


def bind_request(db, request, actor_id):
    # Only the registered template is used, never raw URL/query/body/headers.
    # Included routers can expose a relative route.path. Resolve the effective
    # template against the registered OpenAPI paths, without storing raw input.
    templates = []
    for candidate, operations in request.app.openapi()["paths"].items():
        if request.method.lower() not in operations:
            continue
        names = re.findall(r"\{([^}]+)\}", candidate)
        if set(names) != set(request.path_params):
            continue
        concrete = re.sub(r"\{([^}]+)\}", lambda m: str(request.path_params[m[1]]), candidate)
        if concrete == request.url.path:
            templates.append(candidate)
    if len(templates) != 1 or not templates[0].startswith("/api/") or len(templates[0]) > 150:
        raise RuntimeError("audit action unavailable")
    template = templates[0]
    identifiers = [v for v in request.path_params.values()
                   if isinstance(v, int) or (isinstance(v, str) and v.isdecimal())]
    resource_id = int(identifiers[0]) if identifiers else None
    if resource_id is not None and not 0 <= resource_id <= 9223372036854775807:
        resource_id = None
    db.info["audit_context"] = {
        "actor_id": actor_id, "action": request.method + " " + template,
        "resource_id": resource_id, "result": "committed", "trace_id": trace_id.get(),
        "scope_id": db.info.get("scope_id"),
    }


def record_login(db, actor_id, success):
    db.add(AuditEvent(actor_id=actor_id, action="auth.login", resource_id=None,
                      result="success" if success else "denied", trace_id=trace_id.get()))
    # Login fails closed if the trusted audit store is unavailable.
    db.commit()


@event.listens_for(Session, "before_commit")
def audit_commit(db):
    context = db.info.get("audit_context")
    if context:
        db.add(AuditEvent(**context))


@event.listens_for(AuditEvent, "before_update")
@event.listens_for(AuditEvent, "before_delete")
def immutable_audit(mapper, connection, target):
    raise RuntimeError("audit events are append only")

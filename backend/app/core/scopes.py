"""Request-scoped SQL filtering and write/reference checks for enabled modules.

No header alone grants access. Current membership, role and exact action grant
are all required. NULL legacy resources are hidden. Detached tasks remain off.
"""
from fastapi import HTTPException
from sqlalchemy import and_, event, inspect, or_, select
from sqlalchemy.orm import Session, with_loader_criteria
from ..models.scope import Scope, ScopeMembership
from ..models.test_case import TestCase, TestStep
from ..models.scenario import Scenario, ScenarioStep
from ..models.test_plan import TestPlan, TestPlanCase
from ..models.execution import TestExecution
from ..models.defect import Defect
from ..models.env_config import EnvConfig
from ..models.env_variable import EnvVariable
from ..models.env_db_config import EnvDbConfig
from ..models.audit_event import AuditEvent

SCOPED = (TestCase, TestStep, Scenario, ScenarioStep, TestPlan, TestPlanCase,
          TestExecution, Defect, EnvConfig, EnvVariable, EnvDbConfig, AuditEvent)
REFERENCES = {
    TestStep: (("case_id", TestCase),),
    ScenarioStep: (("scenario_id", Scenario), ("case_id", TestCase)),
    TestPlanCase: (("plan_id", TestPlan), ("case_id", TestCase)),
    TestExecution: (("plan_id", TestPlan), ("case_id", TestCase)),
    Defect: (("execution_id", TestExecution), ("case_id", TestCase)),
    EnvVariable: (("env_config_id", EnvConfig),),
    EnvDbConfig: (("env_config_id", EnvConfig),),
}


def bind_scope(db, request, user):
    value = request.headers.get("X-Scope-ID", "")
    if not value.isascii() or not value.isdecimal() or len(value) > 10:
        raise HTTPException(403)
    scope_id = int(value)
    if not 1 <= scope_id <= 2147483647:
        raise HTTPException(403)
    membership = db.query(ScopeMembership).join(Scope, Scope.id == ScopeMembership.scope_id).filter(
        ScopeMembership.user_id == user.id, ScopeMembership.scope_id == scope_id,
        Scope.is_active.is_(True)).first()
    if not membership or membership.permission not in {"read", "write"}:
        raise HTTPException(403)
    # Reading an export is permitted by its separate exact GET grant.
    if request.method not in {"GET", "HEAD"} and membership.permission != "write":
        raise HTTPException(403)
    db.info["scope_id"] = scope_id
    request.state.scope_id = scope_id
    if request.url.path.startswith("/api/env-configs/") and "env_config_id" in request.path_params:
        parent_id = request.path_params["env_config_id"]
        if db.scalar(select(EnvConfig.id).where(EnvConfig.id == parent_id, EnvConfig.scope_id == scope_id)) is None:
            raise HTTPException(404)


@event.listens_for(Session, "do_orm_execute")
def filter_scope(state):
    scope_id = state.session.info.get("scope_id")
    if scope_id is None:
        return
    if not state.is_orm_statement:
        raise RuntimeError("unscoped statement forbidden in request session")
    if state.is_select or state.is_update or state.is_delete:
        statement = state.statement
        for model in SCOPED:
            conditions = [model.scope_id == scope_id]
            for field, parent in REFERENCES.get(model, ()):
                attribute = getattr(model, field)
                allowed_parent = attribute.in_(select(parent.id).where(parent.scope_id == scope_id))
                empty = attribute.is_(None)
                if model is EnvVariable:
                    empty = or_(empty, attribute == 0)
                conditions.append(or_(empty, allowed_parent))
            if model is Defect:
                conditions.extend(getattr(model, name).is_(None) for name in (
                    "api_case_id", "api_flow_id", "api_run_step_id"))
            statement = statement.options(with_loader_criteria(
                model, and_(*conditions), include_aliases=True))
        state.statement = statement


@event.listens_for(Session, "before_flush")
def validate_scope_writes(db, context, instances):
    scope_id = db.info.get("scope_id")
    if scope_id is None:
        return
    for item in list(db.new) + list(db.dirty) + list(db.deleted):
        if not isinstance(item, SCOPED):
            continue
        is_new = item in db.new
        if is_new and item.scope_id is None:
            item.scope_id = scope_id
        if item.scope_id != scope_id:
            raise HTTPException(404)
        if not is_new and inspect(item).attrs.scope_id.history.has_changes():
            raise HTTPException(403)
        for field, model in REFERENCES.get(type(item), ()):
            value = getattr(item, field)
            if value is None:
                continue
            # Legacy global variables become local to an explicitly chosen
            # scope; env_config_id=0 never bypasses the SQL scope filter.
            if isinstance(item, EnvVariable) and value == 0:
                continue
            if db.scalar(select(model.id).where(model.id == value, model.scope_id == scope_id)) is None:
                raise HTTPException(404)
        if isinstance(item, Defect) and any(getattr(item, key) is not None for key in (
                "api_case_id", "api_flow_id", "api_run_step_id")):
            raise HTTPException(403)

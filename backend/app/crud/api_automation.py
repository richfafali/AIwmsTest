"""接口自动化 CRUD（编号生成、列表查询）"""
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..models.api_automation import (
    ApiCase, ApiFlow, ApiRun, ApiTask, ApiCaseVersion,
)


def _next_no(db: Session, model, prefix: str, field: str) -> str:
    last = db.query(model).order_by(model.id.desc()).first()
    seq = (last.id + 1) if last else 1
    return f"{prefix}-{datetime.now().strftime('%Y')}-{seq:04d}"


def next_case_no(db: Session) -> str:
    return _next_no(db, ApiCase, "APIC", "case_no")


def next_flow_no(db: Session) -> str:
    return _next_no(db, ApiFlow, "APIF", "flow_no")


def next_task_no(db: Session) -> str:
    return _next_no(db, ApiTask, "APIT", "task_no")


def get_cases(db, page=1, size=20, system_name=None, module=None, status=None,
              priority=None, keyword=None) -> dict:
    q = db.query(ApiCase)
    if system_name:
        q = q.filter(ApiCase.system_name == system_name)
    if module:
        q = q.filter(ApiCase.module == module)
    if status:
        q = q.filter(ApiCase.status == status)
    if priority:
        q = q.filter(ApiCase.priority == priority)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(or_(ApiCase.name.like(kw), ApiCase.case_no.like(kw), ApiCase.url.like(kw)))
    total = q.count()
    items = q.order_by(ApiCase.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_flows(db, page=1, size=20, system_name=None, module=None, status=None,
              keyword=None) -> dict:
    q = db.query(ApiFlow)
    if system_name:
        q = q.filter(ApiFlow.system_name == system_name)
    if module:
        q = q.filter(ApiFlow.module == module)
    if status:
        q = q.filter(ApiFlow.status == status)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(or_(ApiFlow.name.like(kw), ApiFlow.flow_no.like(kw)))
    total = q.count()
    items = q.order_by(ApiFlow.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_runs(db, page=1, size=20, run_type=None, status=None, keyword=None) -> dict:
    q = db.query(ApiRun)
    if run_type:
        q = q.filter(ApiRun.run_type == run_type)
    if status:
        q = q.filter(ApiRun.status == status)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(or_(ApiRun.name.like(kw), ApiRun.run_no.like(kw)))
    total = q.count()
    items = q.order_by(ApiRun.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_tasks(db, page=1, size=20, keyword=None, enabled=None) -> dict:
    q = db.query(ApiTask)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(or_(ApiTask.name.like(kw), ApiTask.task_no.like(kw)))
    if enabled is not None:
        q = q.filter(ApiTask.enabled == enabled)
    total = q.count()
    items = q.order_by(ApiTask.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def save_version(db: Session, case: ApiCase, changed_by="系统"):
    """保存用例版本快照，version 从 1 递增"""
    last = (db.query(ApiCaseVersion).filter(ApiCaseVersion.case_id == case.id)
            .order_by(ApiCaseVersion.version.desc()).first())
    version = (last.version + 1) if last else 1
    db.add(ApiCaseVersion(
        case_id=case.id,
        version=version,
        snapshot=_case_snapshot(case),
        changed_by=changed_by,
    ))
    db.commit()


def _case_snapshot(case: ApiCase) -> dict:
    return {
        "name": case.name, "system_name": case.system_name, "module": case.module,
        "method": case.method, "url": case.url, "headers": case.headers,
        "params": case.params, "body_type": case.body_type, "body": case.body,
        "form_data": case.form_data, "assert_rules": case.assert_rules,
        "extract_rules": case.extract_rules, "tags": case.tags,
    }

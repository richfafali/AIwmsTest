"""测试执行 CRUD"""
from typing import Optional, List
from datetime import datetime
from sqlalchemy.orm import Session
from ..models.execution import TestExecution
from ..models.test_case import TestCase
from ..models.defect import Defect
from ..schemas.execution import ExecutionUpdate, BatchExecutionUpdate


def _next_defect_no(db: Session) -> str:
    # Identifier allocation is global; only a scalar sequence value is read.
    from sqlalchemy import select, func
    seq = (db.connection().scalar(select(func.max(Defect.id))) or 0) + 1
    return f"DEF-2026-{seq:04d}"


def get_executions(db: Session, plan_id=None, status=None, executor=None, page=1, size=10) -> dict:
    q = db.query(TestExecution, TestCase).join(
        TestCase, TestExecution.case_id == TestCase.id, isouter=True
    )
    if plan_id:
        q = q.filter(TestExecution.plan_id == plan_id)
    if status:
        q = q.filter(TestExecution.execution_status == status)
    if executor:
        q = q.filter(TestExecution.executor == executor)
    total = q.count()
    rows = q.order_by(TestExecution.id).offset((page - 1) * size).limit(size).all()
    items = []
    for exe, case in rows:
        items.append({
            "id": exe.id,
            "plan_id": exe.plan_id,
            "case_id": exe.case_id,
            "case_no": case.case_no if case else None,
            "case_title": case.title if case else None,
            "wms_module": case.wms_module if case else None,
            "priority": case.priority if case else None,
            "executor": exe.executor,
            "execution_status": exe.execution_status,
            "actual_result": exe.actual_result,
            "executed_at": exe.executed_at,
            "duration": exe.duration,
            "remark": exe.remark,
            "created_at": exe.created_at,
            "updated_at": exe.updated_at,
        })
    return {"items": items, "total": total, "page": page, "size": size}


def get_execution(db: Session, exe_id: int) -> Optional[TestExecution]:
    return db.query(TestExecution).filter(TestExecution.id == exe_id).first()


def update_execution(db: Session, exe_id: int, payload: ExecutionUpdate):
    exe = get_execution(db, exe_id)
    if not exe:
        return None
    exe.execution_status = payload.execution_status
    if payload.actual_result is not None:
        exe.actual_result = payload.actual_result
    if payload.remark is not None:
        exe.remark = payload.remark
    if payload.executor:
        exe.executor = payload.executor
    exe.duration = payload.duration or 0
    if payload.execution_status != "未执行":
        exe.executed_at = datetime.now()
    # 失败/阻塞且附带缺陷标题时创建缺陷
    if payload.defect_title and payload.execution_status in ("失败", "阻塞"):
        defect = Defect(
            defect_no=_next_defect_no(db),
            execution_id=exe.id,
            case_id=exe.case_id,
            title=payload.defect_title,
            severity=payload.defect_severity or "一般",
            status="新建",
            reporter=payload.executor or "系统",
        )
        db.add(defect)
    db.commit()
    db.refresh(exe)
    return exe


def batch_update(db: Session, payload: BatchExecutionUpdate):
    from fastapi import HTTPException
    rows = [get_execution(db, eid) for eid in payload.ids]
    if any(row is None for row in rows):
        raise HTTPException(404)
    updated = 0
    for exe in rows:
        if exe:
            exe.execution_status = payload.execution_status
            if payload.executor:
                exe.executor = payload.executor
            if payload.execution_status != "未执行":
                exe.executed_at = datetime.now()
            updated += 1
    db.commit()
    return updated


def create_defect_for_execution(db: Session, exe_id: int, title: str, severity="一般", reporter="系统"):
    exe = get_execution(db, exe_id)
    if not exe:
        return None
    defect = Defect(
        defect_no=_next_defect_no(db),
        execution_id=exe_id,
        case_id=exe.case_id,
        title=title,
        severity=severity,
        status="新建",
        reporter=reporter,
    )
    db.add(defect)
    db.commit()
    db.refresh(defect)
    return defect

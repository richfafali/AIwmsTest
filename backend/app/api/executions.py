"""测试执行 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.execution import ExecutionUpdate, BatchExecutionUpdate, DefectCreate
from ..schemas.common import ok, fail
from ..crud import execution as crud_exec

router = APIRouter()


@router.get("")
def list_executions(
    plan_id: int = None,
    status: str = None,
    executor: str = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return ok(crud_exec.get_executions(db, plan_id, status, executor, page, size))


@router.get("/{exe_id}")
def get_execution(exe_id: int, db: Session = Depends(get_db)):
    exe = crud_exec.get_execution(db, exe_id)
    if not exe:
        return fail("执行记录不存在", 404)
    return ok(exe)


@router.put("/{exe_id}")
def update_execution(exe_id: int, payload: ExecutionUpdate, db: Session = Depends(get_db)):
    exe = crud_exec.update_execution(db, exe_id, payload)
    if not exe:
        return fail("执行记录不存在", 404)
    return ok({"id": exe.id, "execution_status": exe.execution_status}, "更新成功")


@router.post("/batch-update")
def batch_update(payload: BatchExecutionUpdate, db: Session = Depends(get_db)):
    updated = crud_exec.batch_update(db, payload)
    return ok({"updated": updated}, f"批量更新{updated}条")


@router.post("/{exe_id}/defects")
def add_defect(exe_id: int, payload: DefectCreate, db: Session = Depends(get_db)):
    if not crud_exec.get_execution(db, exe_id):
        return fail("执行记录不存在", 404)
    defect = crud_exec.create_defect_for_execution(
        db, exe_id, payload.title, payload.severity, payload.reporter or "系统"
    )
    return ok({"id": defect.id, "defect_no": defect.defect_no}, "缺陷登记成功")

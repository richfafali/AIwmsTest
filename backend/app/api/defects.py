"""缺陷 API"""
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.execution import DefectUpdate
from ..schemas.common import ok, fail
from ..crud import defect as crud_defect

router = APIRouter()


@router.get("")
def list_defects(
    status: str = None,
    severity: str = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return ok(crud_defect.get_defects(db, status, severity, page, size))


@router.put("/{defect_id}")
def update_defect(defect_id: int, payload: DefectUpdate, db: Session = Depends(get_db)):
    d = crud_defect.update_defect(db, defect_id, payload)
    if not d:
        return fail("缺陷不存在", 404)
    return ok({"id": d.id}, "更新成功")

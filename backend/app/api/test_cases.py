"""测试用例 API"""
from fastapi import APIRouter, Depends, Query, UploadFile, File, Response
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.test_case import TestCaseCreate, TestCaseUpdate
from ..schemas.common import ok, fail
from ..crud import test_case as crud_case
from ..services import import_export_service
from ..services.excel_safety import MAX_FILE_BYTES
from fastapi import HTTPException

router = APIRouter()


@router.get("")
def list_cases(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    wms_module: str = None,
    priority: str = None,
    status: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    result = crud_case.get_cases(db, page, size, wms_module, priority, status, keyword)
    return ok(result)


@router.post("")
def create_case(payload: TestCaseCreate, db: Session = Depends(get_db)):
    case = crud_case.create_case(db, payload)
    return ok({"id": case.id, "case_no": case.case_no}, "创建成功")


@router.get("/export")
def export_cases(
    format: str = "xlsx",
    wms_module: str = None,
    priority: str = None,
    status: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    content, filename, media_type = import_export_service.export_cases(
        db, format, wms_module, priority, status, keyword
    )
    db.commit()  # Audit must be durable before the generated file is returned.
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content=content, media_type=media_type, headers=headers)


@router.get("/{case_id}")
def get_case(case_id: int, db: Session = Depends(get_db)):
    case = crud_case.get_case_with_steps(db, case_id)
    if not case:
        return fail("用例不存在", 404)
    return ok(case)


@router.put("/{case_id}")
def update_case(case_id: int, payload: TestCaseUpdate, db: Session = Depends(get_db)):
    case = crud_case.update_case(db, case_id, payload)
    if not case:
        return fail("用例不存在", 404)
    return ok({"id": case.id}, "更新成功")


@router.delete("/{case_id}")
def delete_case(case_id: int, db: Session = Depends(get_db)):
    if crud_case.delete_case(db, case_id):
        return ok(message="删除成功")
    return fail("用例不存在", 404)


@router.post("/import")
async def import_cases(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(422)
    file_bytes = await file.read(MAX_FILE_BYTES + 1)
    await file.close()
    result = import_export_service.import_cases_from_xlsx(db, file_bytes)
    return ok(result, f"导入完成: 成功{result['success']}条, 失败{result['failed']}条")

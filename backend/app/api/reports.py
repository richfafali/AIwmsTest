"""测试报告 API"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.common import ok, fail
from ..services import report_service

router = APIRouter()


@router.get("/plan/{plan_id}")
def get_plan_report(plan_id: int, db: Session = Depends(get_db)):
    report = report_service.get_plan_report(db, plan_id)
    if not report:
        return fail("计划不存在", 404)
    return ok(report)


@router.get("/plan/{plan_id}/export")
def export_plan_report(plan_id: int, db: Session = Depends(get_db)):
    report = report_service.get_plan_report(db, plan_id)
    if not report:
        return fail("计划不存在", 404)
    buf = report_service.export_report_xlsx(db, plan_id)
    # Commit the server-generated export audit before releasing any bytes.
    db.commit()
    headers = {"Content-Disposition": f'attachment; filename="report_plan_{plan_id}.xlsx"'}
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )

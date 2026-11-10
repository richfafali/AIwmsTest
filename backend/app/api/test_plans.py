"""测试计划 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.test_plan import TestPlanCreate, TestPlanUpdate, PlanCaseAssign
from ..schemas.common import ok, fail
from ..crud import test_plan as crud_plan

router = APIRouter()


@router.get("")
def list_plans(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    status: str = None,
    db: Session = Depends(get_db),
):
    return ok(crud_plan.get_plans(db, page, size, status))


@router.post("")
def create_plan(payload: TestPlanCreate, db: Session = Depends(get_db)):
    plan = crud_plan.create_plan(db, payload)
    return ok({"id": plan.id, "plan_no": plan.plan_no}, "创建成功")


@router.get("/{plan_id}")
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = crud_plan.get_plan(db, plan_id)
    if not plan:
        return fail("计划不存在", 404)
    return ok(plan)


@router.put("/{plan_id}")
def update_plan(plan_id: int, payload: TestPlanUpdate, db: Session = Depends(get_db)):
    plan = crud_plan.update_plan(db, plan_id, payload)
    if not plan:
        return fail("计划不存在", 404)
    return ok({"id": plan.id}, "更新成功")


@router.delete("/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db)):
    if crud_plan.delete_plan(db, plan_id):
        return ok(message="删除成功")
    return fail("计划不存在", 404)


@router.post("/{plan_id}/cases")
def add_cases(plan_id: int, payload: PlanCaseAssign, db: Session = Depends(get_db)):
    added = crud_plan.add_cases(db, plan_id, payload.case_ids)
    return ok({"added": added}, f"关联{len(added)}条用例")


@router.delete("/{plan_id}/cases/{case_id}")
def remove_case(plan_id: int, case_id: int, db: Session = Depends(get_db)):
    if crud_plan.remove_case(db, plan_id, case_id):
        return ok(message="移除成功")
    return fail("关联不存在", 404)


@router.post("/{plan_id}/start")
def start_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = crud_plan.start_plan(db, plan_id)
    if not plan:
        return fail("计划不存在", 404)
    return ok({"id": plan.id, "status": plan.status}, "计划已启动")

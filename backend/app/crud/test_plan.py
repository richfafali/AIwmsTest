"""测试计划 CRUD"""
from typing import Optional, List
from sqlalchemy.orm import Session
from ..models.test_plan import TestPlan, TestPlanCase
from ..models.execution import TestExecution
from ..schemas.test_plan import TestPlanCreate, TestPlanUpdate


def _next_no(db: Session) -> str:
    # Identifier allocation is global; only a scalar sequence value is read.
    from sqlalchemy import select, func
    seq = (db.connection().scalar(select(func.max(TestPlan.id))) or 0) + 1
    return f"PL-2026-{seq:04d}"


def get_plans(db: Session, page=1, size=10, status=None) -> dict:
    q = db.query(TestPlan)
    if status:
        q = q.filter(TestPlan.status == status)
    total = q.count()
    items = q.order_by(TestPlan.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_plan(db: Session, plan_id: int) -> Optional[TestPlan]:
    return db.query(TestPlan).filter(TestPlan.id == plan_id).first()


def create_plan(db: Session, payload: TestPlanCreate) -> TestPlan:
    plan = TestPlan(
        plan_no=_next_no(db),
        name=payload.name,
        wms_module=payload.wms_module,
        version=payload.version,
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
        owner=payload.owner or "系统",
    )
    db.add(plan)
    db.flush()
    for cid in payload.case_ids:
        db.add(TestPlanCase(plan_id=plan.id, case_id=cid))
        db.add(TestExecution(plan_id=plan.id, case_id=cid, execution_status="未执行"))
    db.commit()
    db.refresh(plan)
    return plan


def update_plan(db: Session, plan_id: int, payload: TestPlanUpdate):
    plan = get_plan(db, plan_id)
    if not plan:
        return None
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(plan, k, v)
    db.commit()
    db.refresh(plan)
    return plan


def delete_plan(db: Session, plan_id: int) -> bool:
    plan = get_plan(db, plan_id)
    if not plan:
        return False
    db.query(TestPlanCase).filter(TestPlanCase.plan_id == plan_id).delete()
    db.query(TestExecution).filter(TestExecution.plan_id == plan_id).delete()
    db.delete(plan)
    db.commit()
    return True


def add_cases(db: Session, plan_id: int, case_ids: List[int]):
    added = []
    for cid in case_ids:
        exists = db.query(TestPlanCase).filter(
            TestPlanCase.plan_id == plan_id, TestPlanCase.case_id == cid
        ).first()
        if not exists:
            db.add(TestPlanCase(plan_id=plan_id, case_id=cid))
            db.add(TestExecution(plan_id=plan_id, case_id=cid, execution_status="未执行"))
            added.append(cid)
    db.commit()
    return added


def remove_case(db: Session, plan_id: int, case_id: int) -> bool:
    rel = db.query(TestPlanCase).filter(
        TestPlanCase.plan_id == plan_id, TestPlanCase.case_id == case_id
    ).first()
    if not rel:
        return False
    db.delete(rel)
    db.query(TestExecution).filter(
        TestExecution.plan_id == plan_id, TestExecution.case_id == case_id
    ).delete()
    db.commit()
    return True


def start_plan(db: Session, plan_id: int):
    plan = get_plan(db, plan_id)
    if not plan:
        return None
    plan.status = "执行中"
    db.commit()
    db.refresh(plan)
    return plan

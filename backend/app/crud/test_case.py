"""测试用例 CRUD"""
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..models.test_case import TestCase, TestStep
from ..schemas.test_case import TestCaseCreate, TestCaseUpdate


def _next_case_no(db: Session) -> str:
    # Identifier allocation is global; only a scalar sequence value is read.
    from sqlalchemy import select, func
    seq = (db.connection().scalar(select(func.max(TestCase.id))) or 0) + 1
    return f"TC-2026-{seq:04d}"


def get_cases(
    db: Session,
    page: int = 1,
    size: int = 10,
    wms_module: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    keyword: Optional[str] = None,
) -> dict:
    q = db.query(TestCase)
    if wms_module:
        q = q.filter(TestCase.wms_module == wms_module)
    if priority:
        q = q.filter(TestCase.priority == priority)
    if status:
        q = q.filter(TestCase.status == status)
    if keyword:
        kw = f"%{keyword}%"
        q = q.filter(or_(TestCase.title.like(kw), TestCase.case_no.like(kw)))
    total = q.count()
    items = q.order_by(TestCase.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_case(db: Session, case_id: int) -> Optional[TestCase]:
    return db.query(TestCase).filter(TestCase.id == case_id).first()


def get_case_with_steps(db: Session, case_id: int):
    case = get_case(db, case_id)
    if case:
        case.steps = db.query(TestStep).filter(TestStep.case_id == case_id).order_by(TestStep.step_no).all()
    return case


def create_case(db: Session, payload: TestCaseCreate) -> TestCase:
    case = TestCase(
        case_no=_next_case_no(db),
        title=payload.title,
        wms_module=payload.wms_module,
        sub_module=payload.sub_module,
        case_type=payload.case_type,
        priority=payload.priority,
        pre_condition=payload.pre_condition,
        expected_result=payload.expected_result,
        status=payload.status,
        tags=payload.tags,
        creator=payload.creator or "系统",
    )
    db.add(case)
    db.flush()
    for idx, s in enumerate(payload.steps, 1):
        db.add(TestStep(
            case_id=case.id,
            step_no=s.step_no or idx,
            action=s.action,
            expected=s.expected,
            test_data=s.test_data,
        ))
    db.commit()
    db.refresh(case)
    case.steps = db.query(TestStep).filter(TestStep.case_id == case.id).order_by(TestStep.step_no).all()
    return case


def update_case(db: Session, case_id: int, payload: TestCaseUpdate) -> Optional[TestCase]:
    case = get_case(db, case_id)
    if not case:
        return None
    data = payload.model_dump(exclude_unset=True, exclude={"steps"})
    for k, v in data.items():
        setattr(case, k, v)
    if payload.steps is not None:
        db.query(TestStep).filter(TestStep.case_id == case_id).delete()
        for idx, s in enumerate(payload.steps, 1):
            db.add(TestStep(
                case_id=case_id,
                step_no=s.step_no or idx,
                action=s.action,
                expected=s.expected,
                test_data=s.test_data,
            ))
    db.commit()
    db.refresh(case)
    case.steps = db.query(TestStep).filter(TestStep.case_id == case.id).order_by(TestStep.step_no).all()
    return case


def delete_case(db: Session, case_id: int) -> bool:
    case = get_case(db, case_id)
    if not case:
        return False
    db.query(TestStep).filter(TestStep.case_id == case_id).delete()
    db.delete(case)
    db.commit()
    return True


def get_all_cases(db: Session) -> List[TestCase]:
    return db.query(TestCase).order_by(TestCase.id).all()


def get_cases_by_ids(db: Session, ids: List[int]) -> List[TestCase]:
    return db.query(TestCase).filter(TestCase.id.in_(ids)).all()

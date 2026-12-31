"""业务场景 CRUD"""
from typing import Optional
from sqlalchemy.orm import Session
from ..models.scenario import Scenario, ScenarioStep
from ..schemas.scenario import ScenarioCreate, ScenarioUpdate


def _next_no(db: Session) -> str:
    # Identifier allocation is global; only a scalar sequence value is read.
    from sqlalchemy import select, func
    seq = (db.connection().scalar(select(func.max(Scenario.id))) or 0) + 1
    return f"SC-2026-{seq:04d}"


def get_scenarios(db: Session, page=1, size=10, system=None, wms_module=None, scenario_type=None) -> dict:
    q = db.query(Scenario)
    if system:
        q = q.filter(Scenario.system == system)
    if wms_module:
        q = q.filter(Scenario.wms_module == wms_module)
    if scenario_type:
        q = q.filter(Scenario.scenario_type == scenario_type)
    total = q.count()
    items = q.order_by(Scenario.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_scenario(db: Session, sid: int):
    sc = db.query(Scenario).filter(Scenario.id == sid).first()
    if sc:
        sc.steps = db.query(ScenarioStep).filter(ScenarioStep.scenario_id == sid).order_by(ScenarioStep.step_no).all()
    return sc


def create_scenario(db: Session, payload: ScenarioCreate) -> Scenario:
    sc = Scenario(
        scenario_no=_next_no(db),
        name=payload.name,
        system=payload.system or "WMS",
        wms_module=payload.wms_module,
        description=payload.description,
        scenario_type=payload.scenario_type,
        difficulty=payload.difficulty,
        estimated_duration=payload.estimated_duration,
        creator=payload.creator or "系统",
    )
    db.add(sc)
    db.flush()
    for idx, s in enumerate(payload.steps, 1):
        db.add(ScenarioStep(
            scenario_id=sc.id,
            step_no=s.step_no or idx,
            case_id=s.case_id,
            action=s.action,
            expected=s.expected,
        ))
    db.commit()
    db.refresh(sc)
    sc.steps = db.query(ScenarioStep).filter(ScenarioStep.scenario_id == sc.id).order_by(ScenarioStep.step_no).all()
    return sc


def update_scenario(db: Session, sid: int, payload: ScenarioUpdate):
    sc = get_scenario(db, sid)
    if not sc:
        return None
    data = payload.model_dump(exclude_unset=True, exclude={"steps"})
    for k, v in data.items():
        setattr(sc, k, v)
    if payload.steps is not None:
        db.query(ScenarioStep).filter(ScenarioStep.scenario_id == sid).delete()
        for idx, s in enumerate(payload.steps, 1):
            db.add(ScenarioStep(
                scenario_id=sid,
                step_no=s.step_no or idx,
                case_id=s.case_id,
                action=s.action,
                expected=s.expected,
            ))
    db.commit()
    db.refresh(sc)
    sc.steps = db.query(ScenarioStep).filter(ScenarioStep.scenario_id == sc.id).order_by(ScenarioStep.step_no).all()
    return sc


def delete_scenario(db: Session, sid: int) -> bool:
    sc = get_scenario(db, sid)
    if not sc:
        return False
    db.query(ScenarioStep).filter(ScenarioStep.scenario_id == sid).delete()
    db.delete(sc)
    db.commit()
    return True

"""接口场景编排 API"""
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.api_automation import ApiFlow, ApiFlowStep
from ..schemas.api_automation import ApiFlowCreate, ApiFlowUpdate
from ..schemas.common import ok, fail
from ..crud import api_automation as crud
from ..services.api_executor import start_flow_run

router = APIRouter()


def _write_steps(db: Session, flow_id: int, steps):
    db.query(ApiFlowStep).filter(ApiFlowStep.flow_id == flow_id).delete()
    for idx, s in enumerate(steps or [], 1):
        db.add(ApiFlowStep(
            flow_id=flow_id,
            step_no=s.step_no or idx,
            api_case_id=s.api_case_id,
            name=s.name,
            enabled=s.enabled,
            condition=s.condition,
            loop_count=s.loop_count or 1,
            skip_on_fail=s.skip_on_fail,
            force_pass=s.force_pass,
            extract_rules=s.extract_rules,
            assert_override=s.assert_override,
            retry_count=s.retry_count or 0,
            retry_interval=s.retry_interval or 0,
            on_fail=s.on_fail or "stop",
        ))


@router.get("")
def list_flows(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    system_name: str = None,
    module: str = None,
    status: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    return ok(crud.get_flows(db, page, size, system_name, module, status, keyword))


@router.post("")
def create_flow(payload: ApiFlowCreate, db: Session = Depends(get_db)):
    data = payload.model_dump(exclude={"steps"})
    flow = ApiFlow(flow_no=crud.next_flow_no(db), **data)
    db.add(flow)
    db.commit()
    db.refresh(flow)
    _write_steps(db, flow.id, payload.steps)
    db.commit()
    return ok({"id": flow.id, "flow_no": flow.flow_no}, "创建成功")


@router.get("/{flow_id}")
def get_flow(flow_id: int, db: Session = Depends(get_db)):
    flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
    if not flow:
        return fail("接口场景不存在", 404)
    steps = (db.query(ApiFlowStep).filter(ApiFlowStep.flow_id == flow_id)
             .order_by(ApiFlowStep.step_no, ApiFlowStep.id).all())
    return ok({"flow": flow, "steps": steps})


@router.put("/{flow_id}")
def update_flow(flow_id: int, payload: ApiFlowUpdate, db: Session = Depends(get_db)):
    flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
    if not flow:
        return fail("接口场景不存在", 404)
    for k, v in payload.model_dump(exclude_unset=True, exclude={"steps"}).items():
        setattr(flow, k, v)
    if payload.steps is not None:
        _write_steps(db, flow_id, payload.steps)
    flow.updated_at = datetime.now()
    db.commit()
    return ok({"id": flow.id}, "更新成功")


@router.delete("/{flow_id}")
def delete_flow(flow_id: int, db: Session = Depends(get_db)):
    flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
    if not flow:
        return fail("接口场景不存在", 404)
    db.query(ApiFlowStep).filter(ApiFlowStep.flow_id == flow_id).delete()
    db.delete(flow)
    db.commit()
    return ok(message="删除成功")


@router.get("/{flow_id}/steps")
def list_steps(flow_id: int, db: Session = Depends(get_db)):
    steps = (db.query(ApiFlowStep).filter(ApiFlowStep.flow_id == flow_id)
             .order_by(ApiFlowStep.step_no, ApiFlowStep.id).all())
    return ok({"items": steps, "total": len(steps)})


@router.post("/{flow_id}/copy")
def copy_flow(flow_id: int, db: Session = Depends(get_db)):
    flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
    if not flow:
        return fail("接口场景不存在", 404)
    new = ApiFlow(
        flow_no=crud.next_flow_no(db), name=f"{flow.name}(副本)", system_name=flow.system_name,
        module=flow.module, description=flow.description, env_config_id=flow.env_config_id,
        scenario_id=flow.scenario_id, status="草稿", fail_strategy=flow.fail_strategy,
        creator=flow.creator,
    )
    db.add(new)
    db.commit()
    db.refresh(new)
    steps = db.query(ApiFlowStep).filter(ApiFlowStep.flow_id == flow_id).order_by(ApiFlowStep.step_no).all()
    for s in steps:
        db.add(ApiFlowStep(
            flow_id=new.id, step_no=s.step_no, api_case_id=s.api_case_id, name=s.name,
            enabled=s.enabled, condition=s.condition, loop_count=s.loop_count,
            skip_on_fail=s.skip_on_fail, force_pass=s.force_pass, extract_rules=s.extract_rules,
            assert_override=s.assert_override, retry_count=s.retry_count,
            retry_interval=s.retry_interval, on_fail=s.on_fail,
        ))
    db.commit()
    return ok({"id": new.id, "flow_no": new.flow_no}, "复制成功")


@router.post("/{flow_id}/run")
def run_flow(flow_id: int, payload: dict = None, db: Session = Depends(get_db)):
    flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
    if not flow:
        return fail("接口场景不存在", 404)
    env_config_id = (payload or {}).get("env_config_id")
    run = start_flow_run(db, flow, env_config_id, operator=(payload or {}).get("operator") or "系统")
    return ok({"run_id": run.id, "run_no": run.run_no}, "已开始执行")

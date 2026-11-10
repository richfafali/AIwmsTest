"""业务场景 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.scenario import ScenarioCreate, ScenarioUpdate
from ..schemas.common import ok, fail
from ..crud import scenario as crud_scn

router = APIRouter()


@router.get("")
def list_scenarios(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    system: str = None,
    wms_module: str = None,
    scenario_type: str = None,
    db: Session = Depends(get_db),
):
    return ok(crud_scn.get_scenarios(db, page, size, system, wms_module, scenario_type))


@router.post("")
def create_scenario(payload: ScenarioCreate, db: Session = Depends(get_db)):
    sc = crud_scn.create_scenario(db, payload)
    return ok({"id": sc.id, "scenario_no": sc.scenario_no}, "创建成功")


@router.get("/{scenario_id}")
def get_scenario(scenario_id: int, db: Session = Depends(get_db)):
    sc = crud_scn.get_scenario(db, scenario_id)
    if not sc:
        return fail("场景不存在", 404)
    return ok(sc)


@router.put("/{scenario_id}")
def update_scenario(scenario_id: int, payload: ScenarioUpdate, db: Session = Depends(get_db)):
    sc = crud_scn.update_scenario(db, scenario_id, payload)
    if not sc:
        return fail("场景不存在", 404)
    return ok({"id": sc.id}, "更新成功")


@router.delete("/{scenario_id}")
def delete_scenario(scenario_id: int, db: Session = Depends(get_db)):
    if crud_scn.delete_scenario(db, scenario_id):
        return ok(message="删除成功")
    return fail("场景不存在", 404)


@router.get("/{scenario_id}/preview-cases")
def preview_cases(scenario_id: int, db: Session = Depends(get_db)):
    sc = crud_scn.get_scenario(db, scenario_id)
    if not sc:
        return fail("场景不存在", 404)
    case_ids = [s.case_id for s in sc.steps if s.case_id]
    from ..crud.test_case import get_cases_by_ids
    cases = get_cases_by_ids(db, case_ids) if case_ids else []
    return ok([{"id": c.id, "case_no": c.case_no, "title": c.title} for c in cases])

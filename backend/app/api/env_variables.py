"""环境变量 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.env_variable import EnvVariableCreate, EnvVariableUpdate
from ..schemas.common import ok, fail
from ..crud import env_variable as crud

router = APIRouter()


@router.get("/{env_config_id}/variables")
def list_variables(
    env_config_id: int,
    category: str = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
):
    result = crud.get_variables(db, env_config_id, category, page, size)
    return ok(result)


@router.post("/{env_config_id}/variables")
def create_variable(
    env_config_id: int,
    payload: EnvVariableCreate,
    db: Session = Depends(get_db),
):
    payload.env_config_id = env_config_id
    item = crud.create_variable(db, payload)
    return ok(item, "创建成功")


@router.put("/variables/{var_id}")
def update_variable(
    var_id: int,
    payload: EnvVariableUpdate,
    db: Session = Depends(get_db),
):
    item = crud.update_variable(db, var_id, payload)
    if not item:
        return fail("变量不存在", 404)
    return ok(item, "更新成功")


@router.delete("/variables/{var_id}")
def delete_variable(
    var_id: int,
    db: Session = Depends(get_db),
):
    if not crud.delete_variable(db, var_id):
        return fail("变量不存在", 404)
    return ok(None, "删除成功")

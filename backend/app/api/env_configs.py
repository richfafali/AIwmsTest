"""环境配置 API"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.env_config import EnvConfigCreate, EnvConfigUpdate, EnvConfigOut
from ..schemas.common import ok, fail
from ..crud import env_config as crud
from ..core.db_conn import test_db_connection

router = APIRouter()


class TestConnectionReq(BaseModel):
    db_type: str = "mysql"
    db_host: str = ""
    db_port: int = 3306
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""


@router.get("")
def list_env_configs(
    category: str = None,
    env_type: str = None,
    status: str = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    db: Session = Depends(get_db),
):
    result = crud.get_env_configs(db, category, env_type, status, page, size)
    return ok({
        "items": [EnvConfigOut.model_validate(i).model_dump() for i in result["items"]],
        "total": result["total"],
        "page": page,
        "size": size,
    })


@router.post("")
def create_env_config(payload: EnvConfigCreate, db: Session = Depends(get_db)):
    item = crud.create_env_config(db, payload)
    return ok({"id": item.id}, "创建成功")


@router.put("/{env_id}")
def update_env_config(env_id: int, payload: EnvConfigUpdate, db: Session = Depends(get_db)):
    item = crud.update_env_config(db, env_id, payload)
    if not item:
        return fail("环境配置不存在", 404)
    return ok({"id": item.id}, "更新成功")


@router.delete("/{env_id}")
def delete_env_config(env_id: int, db: Session = Depends(get_db)):
    if not crud.delete_env_config(db, env_id):
        return fail("环境配置不存在", 404)
    return ok(None, "删除成功")


@router.post("/test-connection")
def test_connection(payload: TestConnectionReq):
    """根据数据库类型及连接信息测试数据库连接（使用原生驱动直连）"""
    success, msg = test_db_connection(
        payload.db_type, payload.db_host, payload.db_port,
        payload.db_name, payload.db_user, payload.db_password,
    )
    if success:
        return ok({"connected": True}, msg)
    return fail(msg)

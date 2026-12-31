"""数据库配置 API"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.env_db_config import EnvDbConfigCreate, EnvDbConfigUpdate, EnvDbConfigOut
from ..schemas.common import ok, fail
from ..crud import env_db_config as crud
from ..core.db_conn import test_db_connection

router = APIRouter()


class DbTestConnectionReq(BaseModel):
    db_type: str = "mysql"
    db_host: str = ""
    db_port: int = 3306
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""


def _to_out(item) -> dict:
    return EnvDbConfigOut.model_validate(item).model_dump()


@router.get("/{env_config_id}/db-configs")
def list_db_configs(env_config_id: int, db: Session = Depends(get_db)):
    items = crud.get_db_configs(db, env_config_id)
    return ok({"items": [_to_out(i) for i in items], "total": len(items)})


@router.post("/{env_config_id}/db-configs")
def create_db_config(env_config_id: int, payload: EnvDbConfigCreate, db: Session = Depends(get_db)):
    item = crud.create_db_config(db, env_config_id, payload)
    return ok({"id": item.id}, "创建成功")


@router.put("/db-configs/{db_id}")
def update_db_config(db_id: int, payload: EnvDbConfigUpdate, db: Session = Depends(get_db)):
    item = crud.update_db_config(db, db_id, payload)
    if not item:
        return fail("数据库配置不存在", 404)
    return ok({"id": item.id}, "更新成功")


@router.delete("/db-configs/{db_id}")
def delete_db_config(db_id: int, db: Session = Depends(get_db)):
    if not crud.delete_db_config(db, db_id):
        return fail("数据库配置不存在", 404)
    return ok(None, "删除成功")


@router.post("/db-configs/test-connection")
def test_db_config_connection(payload: DbTestConnectionReq):
    """测试数据库配置连接是否可用"""
    success, msg = test_db_connection(
        payload.db_type, payload.db_host, payload.db_port,
        payload.db_name, payload.db_user, payload.db_password,
    )
    if success:
        return ok({"connected": True}, msg)
    return fail(msg)

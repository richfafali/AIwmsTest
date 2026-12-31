"""数据库配置 CRUD"""
from sqlalchemy.orm import Session
from ..models.env_db_config import EnvDbConfig
from ..schemas.env_db_config import EnvDbConfigCreate, EnvDbConfigUpdate
from ..core.password_storage import password_write


def get_db_configs(db: Session, env_config_id: int) -> list:
    return (
        db.query(EnvDbConfig)
        .filter(EnvDbConfig.env_config_id == env_config_id)
        .order_by(EnvDbConfig.id)
        .all()
    )


def get_db_config(db: Session, db_id: int):
    return db.query(EnvDbConfig).filter(EnvDbConfig.id == db_id).first()


def create_db_config(db: Session, env_config_id: int, payload: EnvDbConfigCreate):
    item = EnvDbConfig(env_config_id=env_config_id, **password_write(payload.model_dump(), creating=True))
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_db_config(db: Session, db_id: int, payload: EnvDbConfigUpdate):
    item = db.query(EnvDbConfig).filter(EnvDbConfig.id == db_id).first()
    if not item:
        return None
    for k, v in password_write(payload.model_dump(exclude_unset=True)).items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return item


def delete_db_config(db: Session, db_id: int):
    item = db.query(EnvDbConfig).filter(EnvDbConfig.id == db_id).first()
    if not item:
        return False
    db.delete(item)
    db.commit()
    return True

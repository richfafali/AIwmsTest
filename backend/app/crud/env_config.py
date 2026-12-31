"""环境配置 CRUD"""
from sqlalchemy.orm import Session
from ..models.env_config import EnvConfig
from ..schemas.env_config import EnvConfigCreate, EnvConfigUpdate
from ..core.password_storage import password_write


def get_env_configs(db: Session, category=None, env_type=None, status=None, page=1, size=20) -> dict:
    q = db.query(EnvConfig)
    if category:
        q = q.filter(EnvConfig.category == category)
    if env_type:
        q = q.filter(EnvConfig.env_type == env_type)
    if status:
        q = q.filter(EnvConfig.status == status)
    q = q.order_by(EnvConfig.category, EnvConfig.site, EnvConfig.system_type, EnvConfig.env_type)
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def get_all_env_configs(db: Session, category=None, env_type=None, status=None) -> list:
    """获取全部环境配置（不分页，供工作台等场景使用）"""
    q = db.query(EnvConfig)
    if category:
        q = q.filter(EnvConfig.category == category)
    if env_type:
        q = q.filter(EnvConfig.env_type == env_type)
    if status:
        q = q.filter(EnvConfig.status == status)
    return q.order_by(EnvConfig.category, EnvConfig.site, EnvConfig.system_type, EnvConfig.env_type).all()


def get_env_config(db: Session, env_id: int):
    return db.query(EnvConfig).filter(EnvConfig.id == env_id).first()


def create_env_config(db: Session, payload: EnvConfigCreate):
    item = EnvConfig(**password_write(payload.model_dump(), creating=True, nullable=False))
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_env_config(db: Session, env_id: int, payload: EnvConfigUpdate):
    item = db.query(EnvConfig).filter(EnvConfig.id == env_id).first()
    if not item:
        return None
    data = password_write(payload.model_dump(exclude_unset=True), nullable=False)
    for k, v in data.items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return item


def delete_env_config(db: Session, env_id: int):
    item = db.query(EnvConfig).filter(EnvConfig.id == env_id).first()
    if not item:
        return False
    db.delete(item)
    db.commit()
    return True

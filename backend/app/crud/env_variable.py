"""环境变量 CRUD"""
from sqlalchemy.orm import Session
from ..models.env_variable import EnvVariable
from ..schemas.env_variable import EnvVariableCreate, EnvVariableUpdate
from ..core.crypto import encrypt, decrypt


def _to_out(item: EnvVariable) -> dict:
    """转换为输出 dict：secret 类型值脱敏"""
    value = item.var_value
    if item.is_encrypted:
        value = "******"
    return {
        "id": item.id,
        "env_config_id": item.env_config_id,
        "var_key": item.var_key,
        "var_value": value,
        "var_type": item.var_type,
        "category": item.category,
        "description": item.description,
        "is_encrypted": item.is_encrypted,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def get_variables(db: Session, env_config_id=None, category=None, page=1, size=20) -> dict:
    q = db.query(EnvVariable)
    if env_config_id is not None:
        q = q.filter(EnvVariable.env_config_id == env_config_id)
    if category:
        q = q.filter(EnvVariable.category == category)
    q = q.order_by(EnvVariable.category, EnvVariable.var_key)
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return {"items": [_to_out(i) for i in items], "total": total, "page": page, "size": size}


def create_variable(db: Session, payload: EnvVariableCreate):
    is_encrypted = 1 if payload.var_type == "secret" else 0
    value = encrypt(payload.var_value) if is_encrypted else payload.var_value
    item = EnvVariable(
        env_config_id=payload.env_config_id,
        var_key=payload.var_key,
        var_value=value,
        var_type=payload.var_type,
        category=payload.category,
        description=payload.description,
        is_encrypted=is_encrypted,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_out(item)


def update_variable(db: Session, var_id: int, payload: EnvVariableUpdate):
    item = db.query(EnvVariable).filter(EnvVariable.id == var_id).first()
    if not item:
        return None
    data = payload.dict(exclude_unset=True)

    # 处理 var_type 变化
    if "var_type" in data:
        new_type = data["var_type"]
        if new_type == "secret" and not item.is_encrypted:
            # 明文转加密
            if "var_value" in data and data["var_value"] != "******":
                item.var_value = encrypt(data["var_value"])
            else:
                item.var_value = encrypt(item.var_value)
            item.is_encrypted = 1
            item.var_type = new_type
            data.pop("var_value", None)
        elif new_type != "secret" and item.is_encrypted:
            # 加密转明文
            if "var_value" in data and data["var_value"] != "******":
                item.var_value = data["var_value"]
            else:
                item.var_value = decrypt(item.var_value)
            item.is_encrypted = 0
            item.var_type = new_type
            data.pop("var_value", None)

    # 处理 var_value 更新
    if "var_value" in data:
        if data["var_value"] == "******":
            # 未修改密码，跳过
            data.pop("var_value")
        elif item.is_encrypted:
            item.var_value = encrypt(data.pop("var_value"))
        else:
            item.var_value = data.pop("var_value")

    for k, v in data.items():
        setattr(item, k, v)

    db.commit()
    db.refresh(item)
    return _to_out(item)


def delete_variable(db: Session, var_id: int):
    item = db.query(EnvVariable).filter(EnvVariable.id == var_id).first()
    if not item:
        return False
    db.delete(item)
    db.commit()
    return True


def get_decrypted_value(db: Session, env_config_id: int, var_key: str) -> str:
    """获取解密后的变量值（供工作台调用）"""
    item = db.query(EnvVariable).filter(
        EnvVariable.env_config_id == env_config_id,
        EnvVariable.var_key == var_key,
    ).first()
    if not item:
        return None
    return decrypt(item.var_value) if item.is_encrypted else item.var_value


def upsert_variable(db: Session, env_config_id: int, var_key: str, var_value: str,
                    var_type="string", category="api", description=None):
    """根据 env_config_id + var_key 创建或更新变量（明文存储）"""
    item = db.query(EnvVariable).filter(
        EnvVariable.env_config_id == env_config_id,
        EnvVariable.var_key == var_key,
    ).first()
    if item:
        item.var_value = var_value
        item.is_encrypted = 0
        if description:
            item.description = description
        db.commit()
        db.refresh(item)
        return _to_out(item)
    item = EnvVariable(
        env_config_id=env_config_id,
        var_key=var_key,
        var_value=var_value,
        var_type=var_type,
        category=category,
        is_encrypted=0,
        description=description or var_key,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_out(item)

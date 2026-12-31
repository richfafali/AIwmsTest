"""Environment metadata has a separate strict DTO and never reads credentials."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.env_config import EnvConfig
from ..schemas.common import ok

router = APIRouter()


class MetadataCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=16)
    env_type: str = Field(min_length=1, max_length=16)
    site: str | None = Field(default=None, max_length=16)
    system_type: str | None = Field(default=None, max_length=16)
    status: Literal["启用", "禁用"] = "禁用"


class MetadataUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=64)
    category: str | None = Field(default=None, min_length=1, max_length=16)
    env_type: str | None = Field(default=None, min_length=1, max_length=16)
    site: str | None = Field(default=None, max_length=16)
    system_type: str | None = Field(default=None, max_length=16)
    status: Literal["启用", "禁用"] | None = None

    @model_validator(mode="after")
    def required_values(self):
        if any(getattr(self, key) is None for key in self.model_fields_set & {"name", "category", "env_type", "status"}):
            raise ValueError("metadata value required")
        return self


COLUMNS = (EnvConfig.id, EnvConfig.name, EnvConfig.category, EnvConfig.env_type,
           EnvConfig.site, EnvConfig.system_type, EnvConfig.status)


@router.get("/metadata")
def list_metadata(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=200),
                  db: Session = Depends(get_db)):
    rows = db.execute(select(*COLUMNS).order_by(EnvConfig.id).offset((page - 1) * size).limit(size)).mappings()
    return ok({"items": [dict(row) for row in rows],
               "total": db.scalar(select(func.count(EnvConfig.id))), "page": page, "size": size})


@router.post("/metadata")
def create_metadata(payload: MetadataCreate, db: Session = Depends(get_db)):
    # A new metadata shell contains no usable connection. Credentials are
    # configured separately by an administrator, never copied from another env.
    item = EnvConfig(**payload.model_dump(), db_host="", db_name="", db_user="", db_password="")
    db.add(item)
    db.commit()
    return ok({"id": item.id})


@router.put("/{env_id}/metadata")
def update_metadata(env_id: int, payload: MetadataUpdate, db: Session = Depends(get_db)):
    values = payload.model_dump(exclude_unset=True)
    if not db.scalar(select(EnvConfig.id).where(EnvConfig.id == env_id)):
        raise HTTPException(status_code=404)
    if values:
        db.query(EnvConfig).filter(EnvConfig.id == env_id).update(values, synchronize_session=False)
        db.commit()
    return ok({"id": env_id})

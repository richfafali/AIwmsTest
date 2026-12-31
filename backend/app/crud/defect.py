"""缺陷 CRUD"""
from typing import Optional
from sqlalchemy.orm import Session
from ..models.defect import Defect
from ..schemas.execution import DefectUpdate


def get_defects(db: Session, status=None, severity=None, page=1, size=10) -> dict:
    q = db.query(Defect)
    if status:
        q = q.filter(Defect.status == status)
    if severity:
        q = q.filter(Defect.severity == severity)
    total = q.count()
    items = q.order_by(Defect.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"items": items, "total": total, "page": page, "size": size}


def update_defect(db: Session, defect_id: int, payload: DefectUpdate):
    d = db.query(Defect).filter(Defect.id == defect_id).first()
    if not d:
        return None
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(d, k, v)
    db.commit()
    db.refresh(d)
    return d

"""数据看板 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.common import ok
from ..services import dashboard_service

router = APIRouter()


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    return ok(dashboard_service.get_overview(db))


@router.get("/execution-progress")
def execution_progress(plan_id: int = None, db: Session = Depends(get_db)):
    return ok(dashboard_service.get_execution_progress(db, plan_id))


@router.get("/pass-rate-trend")
def pass_rate_trend(days: int = Query(30, ge=1, le=180), db: Session = Depends(get_db)):
    return ok(dashboard_service.get_pass_rate_trend(db, days))


@router.get("/module-coverage")
def module_coverage(db: Session = Depends(get_db)):
    return ok(dashboard_service.get_module_coverage(db))


@router.get("/defect-trend")
def defect_trend(days: int = Query(30, ge=1, le=180), db: Session = Depends(get_db)):
    return ok(dashboard_service.get_defect_trend(db, days))


@router.get("/priority-distribution")
def priority_distribution(db: Session = Depends(get_db)):
    return ok(dashboard_service.get_priority_distribution(db))

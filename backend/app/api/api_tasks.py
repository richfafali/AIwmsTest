"""自动化任务中心 API"""
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.api_automation import ApiTask, ApiRun
from ..schemas.api_automation import ApiTaskCreate, ApiTaskUpdate
from ..schemas.common import ok, fail
from ..crud import api_automation as crud
from ..services import scheduler as sched

router = APIRouter()


@router.get("")
def list_tasks(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    keyword: str = None,
    enabled: int = None,
    db: Session = Depends(get_db),
):
    return ok(crud.get_tasks(db, page, size, keyword, enabled))


@router.post("")
def create_task(payload: ApiTaskCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if data.get("target_ids") is not None and not isinstance(data["target_ids"], list):
        data["target_ids"] = [data["target_ids"]]
    task = ApiTask(task_no=crud.next_task_no(db), **data)
    db.add(task)
    db.commit()
    db.refresh(task)
    if task.enabled and task.trigger_type == "cron":
        sched.sync_task(task.id)
    return ok({"id": task.id, "task_no": task.task_no}, "创建成功")


@router.get("/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
    if not task:
        return fail("任务不存在", 404)
    return ok(task)


@router.put("/{task_id}")
def update_task(task_id: int, payload: ApiTaskUpdate, db: Session = Depends(get_db)):
    task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
    if not task:
        return fail("任务不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    if "target_ids" in data and data["target_ids"] is not None and not isinstance(data["target_ids"], list):
        data["target_ids"] = [data["target_ids"]]
    for k, v in data.items():
        setattr(task, k, v)
    task.updated_at = datetime.now()
    db.commit()
    db.refresh(task)
    sched.sync_task(task.id)
    return ok({"id": task.id}, "更新成功")


@router.delete("/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
    if not task:
        return fail("任务不存在", 404)
    db.delete(task)
    db.commit()
    sched.remove_task(task_id)
    return ok(message="删除成功")


@router.post("/{task_id}/run")
def run_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
    if not task:
        return fail("任务不存在", 404)
    runs = sched.trigger_task(db, task, trigger="manual")
    return ok({"runs": runs, "count": len(runs)}, f"已触发 {len(runs)} 个执行")


@router.post("/{task_id}/toggle")
def toggle_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
    if not task:
        return fail("任务不存在", 404)
    task.enabled = 0 if task.enabled else 1
    db.commit()
    db.refresh(task)
    sched.sync_task(task.id)
    return ok({"enabled": task.enabled}, "已启用" if task.enabled else "已停用")

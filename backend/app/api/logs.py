"""操作日志 API"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..deps import get_db
from ..models.operation_log import OperationLog
from ..schemas.common import ok, fail

router = APIRouter()


@router.get("")
def list_logs(
    env_key: str = None,
    level: str = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """查询最近 N 条操作日志（默认 200 条，按时间倒序）"""
    q = db.query(OperationLog)
    if env_key:
        q = q.filter(OperationLog.env_key == env_key)
    if level:
        q = q.filter(OperationLog.level == level)
    rows = q.order_by(desc(OperationLog.created_at)).limit(limit).all()
    # 反转为正序（最早→最新），方便前端追加显示
    rows = list(reversed(rows))
    return ok({
        "items": [{
            "id": r.id,
            "envKey": r.env_key,
            "envName": r.env_name,
            "message": r.message,
            "level": r.level,
            "taskId": r.task_id,
            "createdAt": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "",
        } for r in rows],
        "total": len(rows),
    })


@router.post("")
def create_log(payload: dict, db: Session = Depends(get_db)):
    """写入一条操作日志"""
    message = (payload or {}).get("message") or ""
    if not message.strip():
        return fail("message 不能为空", 400)
    log = OperationLog(
        env_key=(payload or {}).get("envKey") or "",
        env_name=(payload or {}).get("envName") or "",
        message=message,
        level=(payload or {}).get("level") or "info",
        task_id=(payload or {}).get("taskId") or "",
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return ok({"id": log.id}, "已记录")


@router.post("/bulk")
def create_logs_bulk(payload: dict, db: Session = Depends(get_db)):
    """批量写入操作日志（一次事务提交，避免逐条写库造成前端卡顿）"""
    items = (payload or {}).get("items") or []
    logs = []
    for it in items:
        message = (it or {}).get("message") or ""
        if not message.strip():
            continue
        logs.append(OperationLog(
            env_key=it.get("envKey") or "",
            env_name=it.get("envName") or "",
            message=message,
            level=it.get("level") or "info",
            task_id=it.get("taskId") or "",
        ))
    if logs:
        db.add_all(logs)
        db.commit()
    return ok({"count": len(logs)}, f"已记录 {len(logs)} 条")


@router.delete("")
def clear_logs(env_key: str = None, db: Session = Depends(get_db)):
    """清空操作日志（可按环境过滤）"""
    q = db.query(OperationLog)
    if env_key:
        q = q.filter(OperationLog.env_key == env_key)
    count = q.count()
    q.delete(synchronize_session=False)
    db.commit()
    return ok({"deleted": count}, f"已清空 {count} 条日志")

"""进程内定时任务调度器（APScheduler BackgroundScheduler）"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..database import SessionLocal
from ..models.api_automation import ApiTask

_scheduler = None


def trigger_task(db, task: ApiTask, trigger="manual"):
    """按任务目标执行（场景走后台线程，单用例同步），返回本次产生的执行记录列表"""
    # Existing tasks have only mutable owner text, not a trustworthy principal.
    # Keep them inert until a reviewed initiator/scope migration is available.
    raise RuntimeError("background execution quarantined pending initiator authorization")


def _job(task_id: int):
    db = SessionLocal()
    try:
        task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
        if task and task.enabled:
            trigger_task(db, task, trigger="cron")
    except Exception:
        db.rollback()
        print("event=scheduler_task_failed result=error")
    finally:
        db.close()


def _add_task(task: ApiTask):
    if not task.cron_expr:
        return
    try:
        trigger = CronTrigger.from_crontab(task.cron_expr)
    except ValueError:
        print("event=scheduler_cron_invalid result=error")
        return
    _scheduler.add_job(_job, trigger, args=[task.id], id=f"api_task_{task.id}",
                       replace_existing=True, misfire_grace_time=3600)


def reload_tasks():
    """从数据库重新装载所有启用的 cron 任务"""
    if not _scheduler:
        return
    _scheduler.remove_all_jobs()
    db = SessionLocal()
    try:
        tasks = (db.query(ApiTask)
                 .filter(ApiTask.enabled == 1, ApiTask.trigger_type == "cron").all())
        for t in tasks:
            _add_task(t)
    finally:
        db.close()


def sync_task(task_id: int):
    """单个任务新增/更新后同步调度"""
    if not _scheduler:
        return
    job_id = f"api_task_{task_id}"
    try:
        _scheduler.remove_job(job_id)
    except Exception:
        pass
    db = SessionLocal()
    try:
        task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
        if task and task.enabled and task.trigger_type == "cron":
            _add_task(task)
    finally:
        db.close()


def remove_task(task_id: int):
    if not _scheduler:
        return
    try:
        _scheduler.remove_job(f"api_task_{task_id}")
    except Exception:
        pass


def start_scheduler():
    global _scheduler
    if _scheduler:
        return
    _scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    _scheduler.start()
    reload_tasks()
    print("[scheduler] 接口自动化调度器已启动")


def stop_scheduler():
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        print("[scheduler] 接口自动化调度器已停止")

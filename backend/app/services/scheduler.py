"""进程内定时任务调度器（APScheduler BackgroundScheduler）"""
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..database import SessionLocal
from ..models.api_automation import ApiTask, ApiFlow, ApiCase
from .api_executor import start_flow_run, run_single_case

_scheduler = None


def trigger_task(db, task: ApiTask, trigger="manual"):
    """按任务目标执行（场景走后台线程，单用例同步），返回本次产生的执行记录列表"""
    runs = []
    ids = task.target_ids or []
    if not isinstance(ids, list):
        ids = [ids]
    operator = task.owner or "系统"
    for tid in ids:
        try:
            tid = int(tid)
        except (ValueError, TypeError):
            continue
        if task.target_type == "flow":
            flow = db.query(ApiFlow).filter(ApiFlow.id == tid).first()
            if flow:
                runs.append(start_flow_run(db, flow, task.env_config_id, operator, trigger))
        else:
            case = db.query(ApiCase).filter(ApiCase.id == tid).first()
            if case:
                runs.append(run_single_case(db, case, task.env_config_id, operator, trigger))
    if runs:
        task.last_run_id = runs[-1].id
        task.last_run_at = datetime.now()
        task.last_status = runs[-1].status
        db.commit()
    return runs


def _job(task_id: int):
    db = SessionLocal()
    try:
        task = db.query(ApiTask).filter(ApiTask.id == task_id).first()
        if task and task.enabled:
            trigger_task(db, task, trigger="cron")
    except Exception as e:  # noqa
        db.rollback()
        print(f"[scheduler] 任务 {task_id} 执行异常: {e}")
    finally:
        db.close()


def _add_task(task: ApiTask):
    if not task.cron_expr:
        return
    try:
        trigger = CronTrigger.from_crontab(task.cron_expr)
    except ValueError as e:
        print(f"[scheduler] 任务 {task.id} cron 表达式无效: {e}")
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

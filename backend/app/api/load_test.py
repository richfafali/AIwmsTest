"""接口压测 API：正常负载 / 峰值负载 / 持续负载"""
from fastapi import APIRouter
from ..schemas.common import ok, fail
from ..services import load_test_engine as engine

router = APIRouter()


@router.post("/start")
def start(payload: dict):
    """启动压测任务（后台执行，返回任务 id 供轮询）"""
    try:
        task = engine.start_task(payload or {})
    except ValueError as e:
        return fail(str(e), 400)
    return ok(task.snapshot(), "压测任务已启动")


@router.post("/{task_id}/stop")
def stop(task_id: str):
    """停止压测任务"""
    task = engine.get_task(task_id)
    if not task:
        return fail("压测任务不存在", 404)
    if not task.stop():
        return fail("任务已结束，无需停止", 400)
    return ok(task.snapshot(), "已发送停止指令")


@router.get("/{task_id}")
def detail(task_id: str):
    """查询压测任务实时快照"""
    task = engine.get_task(task_id)
    if not task:
        return fail("压测任务不存在", 404)
    return ok(task.snapshot())

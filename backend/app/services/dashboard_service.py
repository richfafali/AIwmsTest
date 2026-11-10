"""看板聚合查询服务"""
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, case as sql_case
from datetime import datetime, timedelta
from ..models.test_case import TestCase
from ..models.test_plan import TestPlan
from ..models.execution import TestExecution
from ..models.defect import Defect
from ..core.enums import WMS_MODULES


def get_overview(db: Session) -> dict:
    total_cases = db.query(func.count(TestCase.id)).scalar() or 0
    total_plans = db.query(func.count(TestPlan.id)).scalar() or 0
    total_execs = db.query(func.count(TestExecution.id)).scalar() or 0
    passed = db.query(func.count(TestExecution.id)).filter(
        TestExecution.execution_status == "通过"
    ).scalar() or 0
    executed = db.query(func.count(TestExecution.id)).filter(
        TestExecution.execution_status != "未执行"
    ).scalar() or 0
    pass_rate = round(passed / executed * 100, 1) if executed else 0.0
    pending_defects = db.query(func.count(Defect.id)).filter(
        Defect.status.in_(["新建", "处理中"])
    ).scalar() or 0
    return {
        "total_cases": total_cases,
        "total_plans": total_plans,
        "total_executions": total_execs,
        "pass_rate": pass_rate,
        "pending_defects": pending_defects,
    }


def get_execution_progress(db: Session, plan_id: int = None) -> dict:
    q = db.query(TestExecution)
    if plan_id:
        q = q.filter(TestExecution.plan_id == plan_id)
    execs = q.all()
    total = len(execs)
    passed = sum(1 for e in execs if e.execution_status == "通过")
    failed = sum(1 for e in execs if e.execution_status == "失败")
    blocked = sum(1 for e in execs if e.execution_status == "阻塞")
    skipped = sum(1 for e in execs if e.execution_status == "跳过")
    pending = sum(1 for e in execs if e.execution_status == "未执行")
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "blocked": blocked,
        "skipped": skipped,
        "pending": pending,
    }


def get_pass_rate_trend(db: Session, days: int = 30) -> list:
    start = datetime.now() - timedelta(days=days)
    rows = db.query(
        func.date(TestExecution.executed_at).label("d"),
        TestExecution.execution_status,
        func.count(TestExecution.id).label("cnt"),
    ).filter(
        TestExecution.executed_at >= start,
        TestExecution.execution_status != "未执行",
    ).group_by("d", TestExecution.execution_status).all()

    date_map = {}
    for d, status, cnt in rows:
        if d not in date_map:
            date_map[d] = {"passed": 0, "executed": 0}
        date_map[d]["executed"] += cnt
        if status == "通过":
            date_map[d]["passed"] += cnt

    result = []
    for i in range(days):
        day = (start + timedelta(days=i + 1)).strftime("%Y-%m-%d")
        info = date_map.get(day)
        rate = round(info["passed"] / info["executed"] * 100, 1) if info and info["executed"] else 0.0
        result.append({"date": day, "value": rate})
    return result


def get_module_coverage(db: Session) -> list:
    result = []
    for mod in WMS_MODULES:
        case_count = db.query(func.count(TestCase.id)).filter(
            TestCase.wms_module == mod
        ).scalar() or 0
        execs = db.query(TestExecution).join(
            TestCase, TestExecution.case_id == TestCase.id
        ).filter(TestCase.wms_module == mod).all()
        executed = sum(1 for e in execs if e.execution_status != "未执行")
        passed = sum(1 for e in execs if e.execution_status == "通过")
        pass_rate = round(passed / executed * 100, 1) if executed else 0.0
        result.append({
            "wms_module": mod,
            "case_count": case_count,
            "executed_count": executed,
            "pass_count": passed,
            "pass_rate": pass_rate,
        })
    return result


def get_defect_trend(db: Session, days: int = 30) -> list:
    start = datetime.now() - timedelta(days=days)
    result = []
    for i in range(days):
        day = (start + timedelta(days=i + 1)).strftime("%Y-%m-%d")
        day_start = datetime.strptime(day, "%Y-%m-%d")
        day_end = day_start + timedelta(days=1)
        new_count = db.query(func.count(Defect.id)).filter(
            Defect.created_at >= day_start, Defect.created_at < day_end
        ).scalar() or 0
        fixed_count = db.query(func.count(Defect.id)).filter(
            Defect.updated_at >= day_start, Defect.updated_at < day_end,
            Defect.status.in_(["已修复", "已验证", "已关闭"]),
        ).scalar() or 0
        closed_count = db.query(func.count(Defect.id)).filter(
            Defect.updated_at >= day_start, Defect.updated_at < day_end,
            Defect.status == "已关闭",
        ).scalar() or 0
        result.append({
            "date": day,
            "new_count": new_count,
            "fixed_count": fixed_count,
            "closed_count": closed_count,
        })
    return result


def get_priority_distribution(db: Session) -> list:
    rows = db.query(
        TestCase.priority, func.count(TestCase.id)
    ).group_by(TestCase.priority).all()
    return [{"name": p, "value": c} for p, c in rows]

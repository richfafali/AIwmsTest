"""测试报告聚合服务"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models.execution import TestExecution
from ..models.test_case import TestCase
from ..models.defect import Defect
from ..models.test_plan import TestPlan
import io
from openpyxl import Workbook


def get_plan_report(db: Session, plan_id: int) -> dict:
    plan = db.query(TestPlan).filter(TestPlan.id == plan_id).first()
    if not plan:
        return None

    execs = db.query(TestExecution, TestCase).join(
        TestCase, TestExecution.case_id == TestCase.id, isouter=True
    ).filter(TestExecution.plan_id == plan_id).all()

    total = len(execs)
    passed = sum(1 for e, _ in execs if e.execution_status == "通过")
    failed = sum(1 for e, _ in execs if e.execution_status == "失败")
    blocked = sum(1 for e, _ in execs if e.execution_status == "阻塞")
    skipped = sum(1 for e, _ in execs if e.execution_status == "跳过")
    pending = sum(1 for e, _ in execs if e.execution_status == "未执行")
    executed = total - pending
    pass_rate = round(passed / executed * 100, 1) if executed else 0.0

    # 按模块分组
    module_map = {}
    for e, c in execs:
        mod = c.wms_module if c else "未知"
        if mod not in module_map:
            module_map[mod] = {"total": 0, "passed": 0, "failed": 0, "blocked": 0, "pending": 0}
        module_map[mod]["total"] += 1
        if e.execution_status == "通过":
            module_map[mod]["passed"] += 1
        elif e.execution_status == "失败":
            module_map[mod]["failed"] += 1
        elif e.execution_status == "阻塞":
            module_map[mod]["blocked"] += 1
        elif e.execution_status == "未执行":
            module_map[mod]["pending"] += 1

    defects = db.query(Defect).filter(Defect.execution_id.in_(
        [e.id for e, _ in execs]
    )).all() if execs else []

    detail = []
    for e, c in execs:
        detail.append({
            "case_no": c.case_no if c else None,
            "case_title": c.title if c else None,
            "wms_module": c.wms_module if c else None,
            "priority": c.priority if c else None,
            "execution_status": e.execution_status,
            "executor": e.executor,
            "actual_result": e.actual_result,
            "executed_at": e.executed_at.strftime("%Y-%m-%d %H:%M:%S") if e.executed_at else None,
            "duration": e.duration,
            "remark": e.remark,
        })

    return {
        "plan": {
            "id": plan.id,
            "plan_no": plan.plan_no,
            "name": plan.name,
            "version": plan.version,
            "status": plan.status,
            "owner": plan.owner,
        },
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "skipped": skipped,
            "pending": pending,
            "executed": executed,
            "pass_rate": pass_rate,
        },
        "by_module": [{"wms_module": k, **v} for k, v in module_map.items()],
        "defects": [
            {
                "defect_no": d.defect_no,
                "title": d.title,
                "severity": d.severity,
                "status": d.status,
                "assignee": d.assignee,
            }
            for d in defects
        ],
        "detail": detail,
    }


def export_report_xlsx(db: Session, plan_id: int) -> io.BytesIO:
    from .excel_safety import escape_formulas
    report = get_plan_report(db, plan_id)
    wb = Workbook()
    # 概览 sheet
    ws1 = wb.active
    ws1.title = "测试概览"
    ws1.append(["计划编号", report["plan"]["plan_no"]])
    ws1.append(["计划名称", report["plan"]["name"]])
    ws1.append(["版本", report["plan"]["version"] or ""])
    ws1.append(["状态", report["plan"]["status"]])
    ws1.append([])
    ws1.append(["用例总数", "通过", "失败", "阻塞", "跳过", "未执行", "通过率(%)"])
    s = report["summary"]
    ws1.append([s["total"], s["passed"], s["failed"], s["blocked"], s["skipped"], s["pending"], s["pass_rate"]])

    # 明细 sheet
    ws2 = wb.create_sheet("执行明细")
    ws2.append(["用例编号", "用例标题", "WMS模块", "优先级", "执行状态", "执行人", "实际结果", "执行时间", "耗时(秒)", "备注"])
    for d in report["detail"]:
        ws2.append([d["case_no"], d["case_title"], d["wms_module"], d["priority"],
                     d["execution_status"], d["executor"], d["actual_result"],
                     d["executed_at"], d["duration"], d["remark"]])

    # 缺陷 sheet
    ws3 = wb.create_sheet("缺陷清单")
    ws3.append(["缺陷编号", "标题", "严重等级", "状态", "指派给"])
    for d in report["defects"]:
        ws3.append([d["defect_no"], d["title"], d["severity"], d["status"], d["assignee"] or ""])

    buf = io.BytesIO()
    escape_formulas(wb)
    wb.save(buf)
    buf.seek(0)
    return buf

"""接口执行报告 API"""
import csv
import io
import json
from datetime import datetime
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.api_automation import ApiRun, ApiRunStep
from ..models.defect import Defect
from ..schemas.common import ok, fail
from ..crud import api_automation as crud

router = APIRouter()


def _next_defect_no(db: Session) -> str:
    last = db.query(Defect).order_by(Defect.id.desc()).first()
    seq = (last.id + 1) if last else 1
    return f"DEF-{datetime.now().strftime('%Y')}-{seq:04d}"


@router.get("")
def list_runs(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    run_type: str = None,
    status: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    return ok(crud.get_runs(db, page, size, run_type, status, keyword))


@router.get("/export")
def export_run(id: int, format: str = "html", db: Session = Depends(get_db)):
    run = db.query(ApiRun).filter(ApiRun.id == id).first()
    if not run:
        return fail("执行记录不存在", 404)
    steps = (db.query(ApiRunStep).filter(ApiRunStep.run_id == id)
             .order_by(ApiRunStep.step_no, ApiRunStep.id).all())

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["步骤", "名称", "状态", "方法", "URL", "响应状态", "耗时(ms)", "失败原因"])
        for s in steps:
            writer.writerow([s.step_no, s.name, s.status, s.req_method, s.req_url,
                             s.resp_status, s.resp_time_ms, s.failure_reason or ""])
        content = "\ufeff" + buf.getvalue()
        headers = {"Content-Disposition": f'attachment; filename="run_{run.run_no}.csv"'}
        return Response(content=content, media_type="text/csv; charset=utf-8", headers=headers)

    rows = "".join(
        f"<tr><td>{s.step_no}</td><td>{s.name or ''}</td>"
        f"<td class='{'p' if s.status == '通过' else 'f'}'>{s.status}</td>"
        f"<td>{s.req_method or ''}</td><td class='url'>{s.req_url or ''}</td>"
        f"<td>{s.resp_status or ''}</td><td>{s.resp_time_ms or ''}</td>"
        f"<td>{(s.failure_reason or '').replace('<', '&lt;')}</td></tr>"
        for s in steps
    )
    html = f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">
<title>执行报告 {run.run_no}</title>
<style>
body{{font-family:-apple-system,'Segoe UI',Roboto,sans-serif;margin:24px;color:#303133}}
h1{{font-size:20px}}
.stats{{display:flex;gap:16px;margin:16px 0}}
.stat{{background:#f5f7fa;border-radius:8px;padding:12px 20px;min-width:100px}}
.stat b{{display:block;font-size:22px;color:#409eff}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{border:1px solid #ebeef5;padding:8px;text-align:left}}
th{{background:#fafafa}}
.p{{color:#67c23a;font-weight:600}}
.f{{color:#f56c6c;font-weight:600}}
.url{{word-break:break-all;max-width:360px}}
</style></head><body>
<h1>接口自动化执行报告 - {run.run_no}</h1>
<p>名称：{run.name or ''}　类型：{run.run_type}　触发：{run.trigger}　
开始：{run.started_at}　耗时：{run.duration} ms</p>
<div class="stats">
<div class="stat">总数<b>{run.total}</b></div>
<div class="stat">通过<b>{run.passed}</b></div>
<div class="stat">失败<b>{run.failed}</b></div>
<div class="stat">阻塞<b>{run.blocked}</b></div>
<div class="stat">跳过<b>{run.skipped}</b></div>
<div class="stat">通过率<b>{run.pass_rate}%</b></div>
</div>
<table><thead><tr><th>步骤</th><th>名称</th><th>状态</th><th>方法</th><th>URL</th>
<th>响应状态</th><th>耗时(ms)</th><th>失败原因</th></tr></thead><tbody>{rows}</tbody></table>
</body></html>"""
    headers = {"Content-Disposition": f'attachment; filename="run_{run.run_no}.html"'}
    return Response(content=html, media_type="text/html; charset=utf-8", headers=headers)


@router.get("/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.query(ApiRun).filter(ApiRun.id == run_id).first()
    if not run:
        return fail("执行记录不存在", 404)
    return ok(run)


@router.get("/{run_id}/steps")
def list_run_steps(run_id: int, db: Session = Depends(get_db)):
    steps = (db.query(ApiRunStep).filter(ApiRunStep.run_id == run_id)
             .order_by(ApiRunStep.step_no, ApiRunStep.id).all())
    return ok({"items": steps, "total": len(steps)})


@router.post("/{run_id}/defect")
def create_defect_from_run(run_id: int, payload: dict, db: Session = Depends(get_db)):
    """执行失败一键提缺陷"""
    run = db.query(ApiRun).filter(ApiRun.id == run_id).first()
    if not run:
        return fail("执行记录不存在", 404)
    data = payload or {}
    step = None
    if data.get("step_id"):
        step = db.query(ApiRunStep).filter(ApiRunStep.id == data["step_id"]).first()
    if step is None:
        step = (db.query(ApiRunStep)
                .filter(ApiRunStep.run_id == run_id, ApiRunStep.status == "失败")
                .order_by(ApiRunStep.id).first())

    # 自动带入执行上下文
    detail = ""
    if step:
        detail = (
            f"\n\n【接口地址】{step.req_method} {step.req_url}"
            f"\n【请求头】{step.req_headers or ''}"
            f"\n【请求体】{step.req_body or ''}"
            f"\n【响应状态】{step.resp_status}"
            f"\n【响应体】{(step.resp_body or '')[:2000]}"
            f"\n【断言结果】{json.dumps(step.assert_results, ensure_ascii=False) if step.assert_results else ''}"
            f"\n【失败原因】{step.failure_reason or ''}"
        )
    title = data.get("title") or (f"[接口自动化] {run.name or run.run_no}"
                                  + (f" - {step.name}" if step else ""))
    defect = Defect(
        defect_no=_next_defect_no(db),
        source_type="api",
        api_case_id=(step.api_case_id if step else None),
        api_flow_id=run.flow_id,
        api_run_step_id=(step.id if step else None),
        title=title[:255],
        severity=data.get("severity") or "一般",
        status="新建",
        reporter=data.get("reporter") or "系统",
        assignee=data.get("assignee"),
    )
    db.add(defect)
    db.commit()
    db.refresh(defect)
    return ok({"id": defect.id, "defect_no": defect.defect_no, "detail": detail.strip()}, "已提交缺陷")

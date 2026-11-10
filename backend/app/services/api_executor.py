"""接口执行引擎：请求发送、单用例执行、场景编排执行"""
import json
import time
import threading
from datetime import datetime

import requests
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models.api_automation import (
    ApiCase, ApiFlow, ApiFlowStep, ApiRun, ApiRunStep,
)
from .variable_engine import build_context, resolve, resolve_obj, extract_json
from .assertion_engine import run_assertions

DEFAULT_TIMEOUT = 30


def join_url(base_url, url):
    """拼接环境域名与前缀路径"""
    url = (url or "").strip()
    if url.lower().startswith("http://") or url.lower().startswith("https://"):
        return url
    if not base_url:
        return url
    return base_url.rstrip("/") + "/" + url.lstrip("/")


def _kv_to_dict(items, ctx):
    """[{key,value,enabled}] -> {key: value}（仅取启用的项，解析占位符）"""
    out = {}
    for it in (items or []):
        if not isinstance(it, dict):
            continue
        if it.get("enabled") is False or it.get("enabled") == 0:
            continue
        k = it.get("key")
        if not k:
            continue
        out[str(k)] = resolve(it.get("value"), ctx)
    return out


def send_request(method, url, headers, params, body_type, body, form_data, files, timeout):
    """发送 HTTP 请求，返回 {status, headers, text, json, time_ms, size, error}"""
    start = time.time()
    result = {"status": None, "headers": {}, "text": "", "json": None,
              "url": url, "time_ms": 0, "size": 0, "error": None}
    try:
        kwargs = {"headers": headers or {}, "params": params or {}, "timeout": timeout or DEFAULT_TIMEOUT}
        bt = (body_type or "json").lower()
        if files:
            kwargs["files"] = files
            if form_data:
                kwargs["data"] = form_data
        elif bt == "json":
            try:
                kwargs["json"] = json.loads(body) if body else {}
            except (ValueError, TypeError):
                kwargs["data"] = body
                kwargs.setdefault("headers", {})["Content-Type"] = "application/json"
        elif bt in ("form", "x-www-form"):
            kwargs["data"] = form_data or {}
        elif bt == "binary":
            kwargs["files"] = files or {}
        else:  # raw
            kwargs["data"] = (body or "").encode("utf-8")

        resp = requests.request(method.upper(), url, **kwargs)
        result["status"] = resp.status_code
        result["url"] = resp.url
        result["headers"] = dict(resp.headers)
        result["text"] = resp.text
        try:
            result["json"] = resp.json()
        except ValueError:
            result["json"] = None
        result["size"] = len(resp.content or b"")
    except requests.exceptions.RequestException as e:
        result["error"] = str(e)
    except Exception as e:  # noqa
        result["error"] = f"{type(e).__name__}: {e}"
    finally:
        result["time_ms"] = int((time.time() - start) * 1000)
    return result


def execute_case(db: Session, case: ApiCase, ctx: dict,
                 assert_override=None, extract_override=None, dataset_row=None,
                 files=None):
    """执行单个接口用例；ctx 会被就地更新（提取变量注入后续步骤）

    返回 dict：请求/响应/断言/通过与否/提取变量
    """
    local_ctx = dict(ctx)
    if dataset_row:
        local_ctx.update(dataset_row)

    headers = _kv_to_dict(case.headers, local_ctx)
    params = _kv_to_dict(case.params, local_ctx)
    form_data = _kv_to_dict(case.form_data, local_ctx)
    body = resolve(case.body, local_ctx) if isinstance(case.body, str) else case.body

    # Token 自动带入（未显式设置 Authorization 时）
    if "Authorization" not in headers and "authorization" not in headers:
        token = local_ctx.get("token") or local_ctx.get("access_token")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    url = join_url(local_ctx.get("base_url"), resolve(case.url, local_ctx))
    timeout = local_ctx.get("api_timeout") or DEFAULT_TIMEOUT

    resp = send_request(
        case.method, url, headers, params,
        case.body_type, body, form_data, files, timeout,
    )

    rules = assert_override if assert_override is not None else case.assert_rules
    assert_results = run_assertions(rules, resp["status"], resp["text"], resp["json"], resp["time_ms"])

    extracted = {}
    extract_rules = extract_override if extract_override is not None else case.extract_rules
    if resp["json"] is not None:
        extracted = extract_json(resp["json"], extract_rules, ctx)   # 写入共享 ctx

    all_pass = all(a["pass"] for a in assert_results) if assert_results else True
    passed = all_pass and resp["error"] is None
    failure_reason = ""
    if resp["error"]:
        failure_reason = resp["error"]
    elif not all_pass:
        failure_reason = "; ".join(
            f"{a['type']}/{a['target'] or ''} {a['operator']} {a['expected']} (实际 {a['actual']})"
            for a in assert_results if not a["pass"]
        )

    return {
        "status": "通过" if passed else "失败",
        "passed": passed,
        "req_method": case.method,
        "req_url": resp.get("url") or url,
        "req_headers": json.dumps(headers, ensure_ascii=False),
        "req_body": json.dumps(
            json.loads(body) if isinstance(body, str) and _is_json(body) else body,
            ensure_ascii=False) if body else (json.dumps(form_data, ensure_ascii=False) if form_data else None),
        "resp_status": resp["status"],
        "resp_headers": json.dumps(resp["headers"], ensure_ascii=False),
        "resp_body": (resp["text"] or "")[:200000],
        "resp_time_ms": resp["time_ms"],
        "resp_size": resp["size"],
        "assert_results": assert_results,
        "failure_reason": failure_reason,
        "extracted_vars": extracted,
    }


def _is_json(text):
    try:
        json.loads(text)
        return True
    except (ValueError, TypeError):
        return False


# ============ 执行记录编号 ============

def _next_run_no(db: Session) -> str:
    last = db.query(ApiRun).order_by(ApiRun.id.desc()).first()
    seq = (last.id + 1) if last else 1
    return f"APIR-{datetime.now().strftime('%Y%m%d')}-{seq:04d}"


def create_run(db: Session, run_type, ref_id, name, env_config_id, trigger, operator,
               flow_id=None) -> ApiRun:
    run = ApiRun(
        run_no=_next_run_no(db),
        run_type=run_type,
        ref_id=ref_id,
        flow_id=flow_id,
        name=name,
        env_config_id=env_config_id,
        trigger=trigger,
        status="运行中",
        operator=operator,
        started_at=datetime.now(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _save_step(db: Session, run_id, seq, step_no, case_id, name, res,
               retry_times=0, force_pass=False, note=""):
    status = res["status"] if res else "阻塞"
    if force_pass and status == "失败":
        status = "通过"
    failure_reason = (res["failure_reason"] if res else note) or ""
    if force_pass and res and res["failure_reason"]:
        failure_reason = f"[强制通过] {res['failure_reason']}"
    row = ApiRunStep(
        run_id=run_id,
        step_no=step_no,
        api_case_id=case_id,
        name=name,
        status=status,
        req_method=(res or {}).get("req_method"),
        req_url=(res or {}).get("req_url"),
        req_headers=(res or {}).get("req_headers"),
        req_body=(res or {}).get("req_body"),
        resp_status=(res or {}).get("resp_status"),
        resp_headers=(res or {}).get("resp_headers"),
        resp_body=(res or {}).get("resp_body"),
        resp_time_ms=(res or {}).get("resp_time_ms"),
        resp_size=(res or {}).get("resp_size"),
        assert_results=(res or {}).get("assert_results"),
        failure_reason=failure_reason,
        extracted_vars=(res or {}).get("extracted_vars"),
        retry_times=retry_times,
    )
    db.add(row)
    return row, status


# ============ 单用例执行 ============

def run_single_case(db: Session, case: ApiCase, env_config_id=None, operator="系统",
                    trigger="manual") -> ApiRun:
    """同步执行单个接口用例，落库并返回执行记录"""
    run = create_run(db, "case", case.id, case.name,
                     env_config_id or case.env_config_id, trigger, operator)
    ctx = build_context(db, run.env_config_id)
    res = execute_case(db, case, ctx)
    _save_step(db, run.id, 1, 1, case.id, case.name, res)
    _finish_run(db, run, [res["status"]])
    return run


def _finish_run(db: Session, run: ApiRun, statuses: list):
    total = len(statuses)
    passed = sum(1 for s in statuses if s == "通过")
    failed = sum(1 for s in statuses if s == "失败")
    blocked = sum(1 for s in statuses if s == "阻塞")
    skipped = sum(1 for s in statuses if s == "跳过")
    run.total = total
    run.passed = passed
    run.failed = failed
    run.blocked = blocked
    run.skipped = skipped
    run.pass_rate = int(passed * 100 / total) if total else 0
    if failed == 0 and blocked == 0:
        run.status = "成功"
    elif passed == 0:
        run.status = "失败"
    else:
        run.status = "部分失败"
    run.finished_at = datetime.now()
    if run.started_at:
        run.duration = int((run.finished_at - run.started_at).total_seconds() * 1000)
    db.commit()
    db.refresh(run)


# ============ 场景编排执行 ============

def _eval_cond(condition, ctx) -> bool:
    c = (condition or "").strip()
    if not c:
        return True
    for op in ("==", "!=", ">=", "<=", ">", "<"):
        if op in c:
            left, right = c.split(op, 1)
            lv = resolve(left.strip(), ctx).strip().strip("\"'")
            rv = resolve(right.strip(), ctx).strip().strip("\"'")
            if op in ("==",):
                return lv == rv
            if op == "!=":
                return lv != rv
            try:
                a, b = float(lv), float(rv)
            except ValueError:
                return False
            return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    v = resolve(c, ctx).strip().strip("\"'")
    return v not in ("", "0", "false", "False", "none", "None", "null")


def execute_flow_run(run_id: int, flow_id: int):
    """在后台线程执行整条场景；使用独立数据库会话"""
    db = SessionLocal()
    try:
        run = db.query(ApiRun).filter(ApiRun.id == run_id).first()
        flow = db.query(ApiFlow).filter(ApiFlow.id == flow_id).first()
        if not run or not flow:
            return
        ctx = build_context(db, run.env_config_id or flow.env_config_id)
        steps = (db.query(ApiFlowStep)
                 .filter(ApiFlowStep.flow_id == flow_id)
                 .order_by(ApiFlowStep.step_no, ApiFlowStep.id).all())

        statuses = []
        seq = 0
        for step in steps:
            case = db.query(ApiCase).filter(ApiCase.id == step.api_case_id).first()
            name = step.name or (case.name if case else f"步骤{step.step_no}")
            if not step.enabled:
                continue
            if step.condition and not _eval_cond(step.condition, ctx):
                seq += 1
                row, _ = _save_step(db, run.id, seq, step.step_no, step.api_case_id, name, None, note="条件不满足")
                row.status = "跳过"
                statuses.append("跳过")
                continue
            if case is None:
                seq += 1
                row, _ = _save_step(db, run.id, seq, step.step_no, step.api_case_id, name, None,
                                    note="接口用例不存在")
                statuses.append("阻塞")
                if flow.fail_strategy == "stop":
                    break
                continue

            loops = max(1, step.loop_count or 1)
            step_status = "通过"
            for _ in range(loops):
                res = None
                retry = 0
                max_retry = step.retry_count or 0
                for attempt in range(max_retry + 1):
                    res = execute_case(db, case, ctx, step.assert_override,
                                       step.extract_rules)
                    if res["passed"]:
                        break
                    retry = attempt + 1
                    if attempt < max_retry and (step.retry_interval or 0) > 0:
                        time.sleep(step.retry_interval)
                seq += 1
                _, st = _save_step(db, run.id, seq, step.step_no, case.id, name, res,
                                   retry_times=retry, force_pass=bool(step.force_pass))
                statuses.append(st)
                if st == "失败":
                    step_status = "失败"
                    break
                if st == "阻塞":
                    step_status = "阻塞"
                    break

            db.commit()
            if step_status == "失败":
                if step.force_pass:
                    continue
                if step.skip_on_fail or (step.on_fail or "stop") == "continue":
                    continue
                if flow.fail_strategy == "continue":
                    continue
                break
            if step_status == "阻塞" and flow.fail_strategy == "stop":
                break

        _finish_run(db, run, statuses)
    except Exception as e:  # noqa
        db.rollback()
        try:
            run = db.query(ApiRun).filter(ApiRun.id == run_id).first()
            if run:
                run.status = "失败"
                run.finished_at = datetime.now()
                db.commit()
        except Exception:
            pass
        print(f"[api_executor] 流程执行异常: {e}")
    finally:
        db.close()


def start_flow_run(db: Session, flow: ApiFlow, env_config_id=None, operator="系统",
                   trigger="manual") -> ApiRun:
    """创建执行记录并启动后台线程执行"""
    run = create_run(db, "flow", flow.id, flow.name,
                     env_config_id or flow.env_config_id, trigger, operator, flow_id=flow.id)
    t = threading.Thread(target=execute_flow_run, args=(run.id, flow.id), daemon=True)
    t.start()
    return run

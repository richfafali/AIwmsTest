"""接口调试工作台 API"""
import json
from fastapi import APIRouter, Depends, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import desc
from ..deps import get_db
from ..models.api_automation import ApiDebugHistory, ApiCase, ApiDebugFolder, ApiDebugRequest
from ..schemas.common import ok, fail
from ..crud import api_automation as crud
from ..services.variable_engine import build_context, resolve
from ..services.api_executor import send_request, join_url, _kv_to_dict

router = APIRouter()


def _prepare(payload: dict, files=None, file_field=None):
    """根据调试入参构建请求参数"""
    ctx = payload.get("_ctx") or {}
    headers = _kv_to_dict(payload.get("headers"), ctx)
    params = _kv_to_dict(payload.get("params"), ctx)
    form_data = _kv_to_dict(payload.get("form_data"), ctx)
    body = payload.get("body")
    if isinstance(body, str):
        body = resolve(body, ctx)
    url = join_url(payload.get("_base_url"), resolve(payload.get("url"), ctx))
    if (payload.get("method") or "GET").upper() not in ("GET", "HEAD", "OPTIONS"):
        pass
    return headers, params, form_data, body, url


def _run_send(db: Session, payload: dict, files=None, operator="系统"):
    env_config_id = payload.get("env_config_id")
    ctx = build_context(db, env_config_id)
    # 允许前端传入的临时变量并入上下文
    if payload.get("variables"):
        ctx.update(payload["variables"])
    full = dict(payload)
    full["_ctx"] = ctx
    full["_base_url"] = ctx.get("base_url")
    headers, params, form_data, body, url = _prepare(full, files)
    # Token 自动带入
    if "Authorization" not in headers and "authorization" not in headers:
        token = ctx.get("token") or ctx.get("access_token")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    timeout = ctx.get("api_timeout") or 30
    resp = send_request(
        payload.get("method", "GET"), url, headers, params,
        payload.get("body_type", "json"), body, form_data,
        files, timeout,
    )
    # 记录调试历史
    his_id = None
    try:
        his = ApiDebugHistory(
            method=payload.get("method", "GET"),
            url=url,
            headers=json.dumps(headers, ensure_ascii=False),
            params=json.dumps(params, ensure_ascii=False),
            body=body if isinstance(body, str) else json.dumps(body, ensure_ascii=False) if body else None,
            body_type=payload.get("body_type", "json"),
            env_config_id=env_config_id,
            resp_status=resp.get("status"),
            resp_time_ms=resp.get("time_ms"),
            variables_snapshot=payload.get("variables_snapshot"),
            operator=operator,
        )
        db.add(his)
        db.flush()
        his_id = his.id
        db.commit()
    except Exception:  # noqa
        db.rollback()

    return resp, url, headers, params, body, form_data, his_id


@router.post("/send")
def debug_send(payload: dict, db: Session = Depends(get_db)):
    """发送调试请求（JSON 入参，服务端发起，绕过 CORS）"""
    resp, url, headers, params, body, form_data, his_id = _run_send(db, payload or {})
    return ok({
        "request": {"method": (payload or {}).get("method"), "url": url,
                    "headers": headers, "params": params, "body": body, "form_data": form_data},
        "response": resp,
        "history_id": his_id,
    })


@router.post("/send-upload")
async def debug_send_upload(
    payload: str = Form(...),
    files: list = File(None),
    db: Session = Depends(get_db),
):
    """带文件上传的调试请求（multipart: payload=JSON 字符串 + files 文件）"""
    try:
        data = json.loads(payload)
    except ValueError:
        return fail("payload 不是合法 JSON", 400)

    file_map = {}
    field = data.get("file_field") or "file"
    for f in (files or []):
        try:
            file_map[f.filename] = (f.filename, await f.read())
            file_map[field] = (f.filename, file_map[f.filename][1])
        except Exception:  # noqa
            pass
    # 仅保留下用于 requests 的 {filename: (filename, bytes)} 形式
    upload = {field: file_map[field]} if field in file_map else file_map

    resp, url, headers, params, body, form_data, his_id = _run_send(db, data, files=upload)
    return ok({
        "request": {"method": data.get("method"), "url": url,
                    "headers": headers, "params": params, "body": body, "form_data": form_data},
        "response": resp,
        "history_id": his_id,
    })


@router.get("/var-names")
def list_var_names(env_config_id: int = Query(None), db: Session = Depends(get_db)):
    """当前环境可用的变量名（含全局变量），供前端提示/校验使用"""
    ctx = build_context(db, env_config_id)
    return ok({"keys": sorted(k for k in ctx.keys() if not str(k).startswith("$"))})


@router.post("/preview")
def debug_preview(payload: dict, db: Session = Depends(get_db)):
    """预览渲染后的完整请求报文（不发送请求）"""
    data = payload or {}
    ctx = build_context(db, data.get("env_config_id"))
    if data.get("variables"):
        ctx.update(data["variables"])
    full = dict(data)
    full["_ctx"] = ctx
    full["_base_url"] = ctx.get("base_url")
    headers, params, form_data, body, url = _prepare(full)
    if "Authorization" not in headers and "authorization" not in headers:
        token = ctx.get("token") or ctx.get("access_token")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return ok({
        "method": data.get("method", "GET"), "url": url,
        "headers": headers, "params": params,
        "body_type": data.get("body_type", "json"),
        "body": body, "form_data": form_data,
    })


@router.get("/history")
def list_history(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(ApiDebugHistory).order_by(desc(ApiDebugHistory.id)).limit(limit).all()
    return ok({"items": rows, "total": len(rows)})


@router.delete("/history")
def clear_history(db: Session = Depends(get_db)):
    count = db.query(ApiDebugHistory).count()
    db.query(ApiDebugHistory).delete(synchronize_session=False)
    db.commit()
    return ok({"deleted": count}, f"已清空 {count} 条历史")


@router.post("/history/{his_id}/save-as-case")
def save_as_case(his_id: int, payload: dict, db: Session = Depends(get_db)):
    """把调试记录一键沉淀为接口用例"""
    his = db.query(ApiDebugHistory).filter(ApiDebugHistory.id == his_id).first()
    if not his:
        return fail("调试记录不存在", 404)
    data = payload or {}
    case = ApiCase(
        case_no=crud.next_case_no(db),
        name=data.get("name") or f"{his.method} {his.url}"[:200],
        system_name=data.get("system_name") or "OMS",
        module=data.get("module"),
        priority=data.get("priority") or "P2",
        status=data.get("status") or "已生效",
        method=his.method,
        url=data.get("url") or his.url,
        headers=json.loads(his.headers) if his.headers else None,
        params=json.loads(his.params) if his.params else None,
        body_type=his.body_type or "json",
        body=his.body,
        assert_rules=data.get("assert_rules") or [],
        extract_rules=data.get("extract_rules") or [],
        env_config_id=his.env_config_id,
        creator=data.get("creator") or "系统",
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return ok({"id": case.id, "case_no": case.case_no}, "已保存为接口用例")


# ==================== 接口集合（系统 → 文件夹 → 请求） ====================

def _req_brief(r: ApiDebugRequest) -> dict:
    return {
        "id": r.id, "folder_id": r.folder_id, "system_name": r.system_name,
        "name": r.name, "method": r.method, "url": r.url,
    }


def _req_full(r: ApiDebugRequest) -> dict:
    return {
        "id": r.id, "folder_id": r.folder_id, "system_name": r.system_name,
        "name": r.name, "method": r.method, "url": r.url,
        "headers": r.headers, "params": r.params,
        "body_type": r.body_type, "body": r.body, "form_data": r.form_data,
        "file_field": r.file_field, "env_config_id": r.env_config_id,
        "assert_rules": r.assert_rules, "extract_rules": r.extract_rules,
        "temp_variables": r.temp_variables or [], "csv_enabled": r.csv_enabled or 0,
    }


def _apply_request_fields(r: ApiDebugRequest, data: dict):
    for field in ("name", "method", "url", "body_type", "body", "file_field", "system_name", "csv_enabled"):
        if field in data and data[field] is not None:
            setattr(r, field, data[field])
    for field in ("headers", "params", "form_data", "assert_rules", "extract_rules", "temp_variables"):
        if field in data:
            setattr(r, field, data[field])
    if "env_config_id" in data:
        r.env_config_id = data["env_config_id"]
    if "folder_id" in data:
        r.folder_id = data["folder_id"]


@router.get("/collections")
def list_collections(db: Session = Depends(get_db)):
    """集合树：系统 → 文件夹 → 已保存请求（简要信息）"""
    folders = (db.query(ApiDebugFolder)
               .order_by(ApiDebugFolder.system_name, ApiDebugFolder.sort_order, ApiDebugFolder.id)
               .all())
    reqs = db.query(ApiDebugRequest).order_by(ApiDebugRequest.sort_order, ApiDebugRequest.id).all()
    by_folder = {}
    for r in reqs:
        by_folder.setdefault(r.folder_id, []).append(_req_brief(r))
    sys_map = {}
    for f in folders:
        sys_map.setdefault(f.system_name or "未分类", []).append({
            "id": f.id, "name": f.name, "system_name": f.system_name,
            "requests": by_folder.get(f.id, []),
        })
    systems = [{"system_name": k, "folders": v} for k, v in sys_map.items()]
    return ok({"systems": systems})


@router.post("/folders")
def create_folder(payload: dict, db: Session = Depends(get_db)):
    """新建文件夹"""
    data = payload or {}
    name = (data.get("name") or "").strip()
    if not name:
        return fail("文件夹名称不能为空", 400)
    folder = ApiDebugFolder(
        system_name=data.get("system_name") or "",
        name=name,
        sort_order=data.get("sort_order") or 0,
    )
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return ok({"id": folder.id, "name": folder.name, "system_name": folder.system_name}, "文件夹已创建")


@router.put("/folders/{folder_id}")
def update_folder(folder_id: int, payload: dict, db: Session = Depends(get_db)):
    """重命名文件夹"""
    folder = db.query(ApiDebugFolder).filter(ApiDebugFolder.id == folder_id).first()
    if not folder:
        return fail("文件夹不存在", 404)
    name = (payload or {}).get("name")
    if name:
        folder.name = name
    db.commit()
    return ok({"id": folder.id, "name": folder.name}, "已更新")


@router.delete("/folders/{folder_id}")
def delete_folder(folder_id: int, db: Session = Depends(get_db)):
    """删除文件夹（同时删除其下请求）"""
    folder = db.query(ApiDebugFolder).filter(ApiDebugFolder.id == folder_id).first()
    if not folder:
        return fail("文件夹不存在", 404)
    db.query(ApiDebugRequest).filter(ApiDebugRequest.folder_id == folder_id).delete(synchronize_session=False)
    db.delete(folder)
    db.commit()
    return ok({"deleted": folder_id}, "文件夹及其请求已删除")


@router.post("/requests")
def create_request(payload: dict, db: Session = Depends(get_db)):
    """在指定文件夹下新增请求（默认为该文件夹所属系统的数据）"""
    data = payload or {}
    req = ApiDebugRequest(
        folder_id=data.get("folder_id"),
        system_name=data.get("system_name") or "",
        name=data.get("name") or "New Request",
        method=(data.get("method") or "GET").upper(),
    )
    _apply_request_fields(req, data)
    db.add(req)
    db.commit()
    db.refresh(req)
    return ok(_req_full(req), "请求已创建")


@router.get("/requests/{req_id}")
def get_request(req_id: int, db: Session = Depends(get_db)):
    req = db.query(ApiDebugRequest).filter(ApiDebugRequest.id == req_id).first()
    if not req:
        return fail("请求不存在", 404)
    return ok(_req_full(req))


@router.put("/requests/{req_id}")
def update_request(req_id: int, payload: dict, db: Session = Depends(get_db)):
    """保存/更新集合中的请求"""
    req = db.query(ApiDebugRequest).filter(ApiDebugRequest.id == req_id).first()
    if not req:
        return fail("请求不存在", 404)
    _apply_request_fields(req, payload or {})
    db.commit()
    return ok(_req_full(req), "已保存")


@router.delete("/requests/{req_id}")
def delete_request(req_id: int, db: Session = Depends(get_db)):
    req = db.query(ApiDebugRequest).filter(ApiDebugRequest.id == req_id).first()
    if not req:
        return fail("请求不存在", 404)
    db.delete(req)
    db.commit()
    return ok({"deleted": req_id}, "请求已删除")

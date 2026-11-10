"""WMS 操作 API（登录等）"""
import json
import time
import hashlib
import urllib.request
import urllib.error
import urllib.parse
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..deps import get_db
from ..crud.env_variable import get_decrypted_value, upsert_variable
from ..models.env_config import EnvConfig
from ..schemas.common import ok, fail

router = APIRouter()


@router.post("/login")
def wms_login(config_id: int, db: Session = Depends(get_db)):
    """调用 WMS 登录接口"""
    # 从环境变量读取配置
    base_url = get_decrypted_value(db, config_id, "wms_base_url") or ""
    login_path = get_decrypted_value(db, config_id, "wms_login_path") or "*.login"
    username = get_decrypted_value(db, config_id, "wms_username") or ""
    password = get_decrypted_value(db, config_id, "wms_password") or ""
    locale = get_decrypted_value(db, config_id, "wms_locale") or "zh"
    module = get_decrypted_value(db, config_id, "wms_module") or "training"
    timezone = get_decrypted_value(db, config_id, "wms_timezone") or "Asia/Shanghai"

    if not base_url or not username or not password:
        return fail("环境变量缺少 wms_base_url / wms_username / wms_password", 400)

    # SHA1 加密密码
    pwd_sha1 = hashlib.sha1(password.encode()).hexdigest()

    payload = {
        "login_name": username,
        "password": pwd_sha1,
        "locale": locale,
        "module": module,
        "timezone": timezone,
    }

    url = f"{base_url.rstrip('/')}/{login_path}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            auth_token = resp.headers.get("authorization", "")
            result = json.loads(body)
            thorn = result.get("thornMessageKey", {})
            if not thorn.get("errorMessage", True):
                # 登录成功
                user_info = json.loads(thorn.get("message", "{}"))
                return ok({
                    "success": True,
                    "user": user_info.get("user", {}),
                    "token": auth_token,
                    "message": f"登录成功: {user_info.get('user', {}).get('name', username)}",
                }, "WMS登录成功")
            else:
                return fail(thorn.get("message", "登录失败"), 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"登录异常: {str(e)}", 500)


@router.get("/get-variable")
def wms_get_variable(config_id: int, key: str, db: Session = Depends(get_db)):
    """查询单个环境变量值"""
    value = get_decrypted_value(db, config_id, key) or ""
    return ok({"varKey": key, "varValue": value}, "success")


@router.post("/get-token")
def wms_get_token(config_id: int, db: Session = Depends(get_db)):
    """调用 WMS 获取 Token 接口（/index/getTokenForPassword），成功后写入环境变量 wms_token"""
    base_url = get_decrypted_value(db, config_id, "wms_base_url") or ""
    username = get_decrypted_value(db, config_id, "wms_username") or ""
    password = get_decrypted_value(db, config_id, "wms_password") or ""

    if not base_url or not username or not password:
        return fail("环境变量缺少 wms_base_url / wms_username / wms_password", 400)

    url = f"{base_url.rstrip('/')}/index/getTokenForPassword"
    payload = {"username": username, "password": password}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("App", "ADMIN")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            rt_code = result.get("rt_code", -1)
            if rt_code == 0:
                token_data = result.get("data", {})
                token = token_data.get("token", "")
                # 将 token 写入环境变量，方便后续接口调用
                if token:
                    upsert_variable(db, config_id, "wms_token", token,
                                    description="WMS 接口 Token")
                return ok({
                    "success": True,
                    "token": token,
                    "expire": token_data.get("expire", ""),
                    "tokenType": token_data.get("tokenType", ""),
                    "refreshToken": token_data.get("refreshToken", ""),
                    "groupCode": token_data.get("groupCode", ""),
                    "warehouseCode": token_data.get("warehouseCode", ""),
                    "saved": True,
                }, "获取Token成功并已写入环境变量")
            else:
                return fail(result.get("rt_msg", "获取Token失败"), 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"获取Token异常: {str(e)}", 500)


@router.get("/bill-types")
def wms_bill_types(config_id: int, db: Session = Depends(get_db)):
    """查询 WMS 入库类单据类型（供新增入库通知单下拉选择）"""
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 404)

    try:
        if cfg.db_type == "postgresql":
            import psycopg2
            conn = psycopg2.connect(
                host=cfg.db_host, port=cfg.db_port,
                user=cfg.db_user, password=cfg.db_password,
                dbname=cfg.db_name, connect_timeout=8,
            )
            cur = conn.cursor()
            # qualified=1 入库类；限定业务类型，排除 TEST 等测试垃圾数据
            cur.execute(
                'SELECT code, name, type FROM "public"."wms_bill_type" '
                "WHERE qualified=1 AND status=1 AND type IN ('PO','PR','TH_RK','YP_RK') ORDER BY id"
            )
            items = [{"code": r[0], "name": r[1], "type": r[2]} for r in cur.fetchall()]
            cur.close()
            conn.close()
        else:
            return fail(f"暂不支持的数据库类型：{cfg.db_type}", 400)
        return ok({"items": items})
    except Exception as e:
        return fail(f"查询单据类型失败：{e}", 500)


@router.post("/create-asn")
def wms_create_asn(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 WMS 创建入库通知单接口（/asn/addOrderByErp）
    使用 wms_dgxc_url 作为接口地址，wms_token 作为认证。
    """
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""

    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先点击获取Token", 400)

    url = f"{base_url.rstrip('/')}/asn/addOrderByErp"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("App", "ADMIN")
    req.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            # 创建成功后把 orderCode 写入环境变量 wms_asn_code
            order_code = payload.get("orderCode", "")
            if order_code and result.get("rt_code") == 0:
                upsert_variable(db, config_id, "wms_asn_code", order_code,
                                description="最近创建的入库通知单号")
            return ok({
                "result": result,
                "requestUrl": url,
                "orderCode": order_code,
                "saved": result.get("rt_code") == 0,
            }, "创建入库通知单成功")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return fail(f"WMS返回错误({e.code}): {body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"创建入库通知单异常: {str(e)}", 500)



@router.post("/create-pickticket")
def wms_create_pickticket(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 WMS 创建发货单接口（/wms/pickTicket/addPickTicketByErp）
    使用 wms_dgxc_url 作为接口地址，wms_token 作为认证。
    成功后把 orderCode 写入环境变量 wms_pickticket_code。
    """
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""

    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先点击获取Token", 400)

    url = f"{base_url.rstrip('/')}/wms/pickTicket/addPickTicketByErp"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("App", "ADMIN")
    req.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            order_code = payload.get("orderCode", "")
            rt_code = result.get("rt_code")
            rt_msg = result.get("rt_msg") or result.get("msg") or ""
            if rt_code == 0:
                if order_code:
                    upsert_variable(db, config_id, "wms_pickticket_code", order_code,
                                    description="最近创建的发货单号")
                return ok({
                    "result": result,
                    "requestUrl": url,
                    "orderCode": order_code,
                    "saved": True,
                }, "创建发货单成功")
            # WMS 内部失败：返回 fail，并附带 WMS 的真实原因
            return fail(rt_msg or f"WMS返回失败 rt_code={rt_code}", 400, {
                "result": result,
                "requestUrl": url,
                "orderCode": order_code,
                "saved": False,
            })
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return fail(f"WMS返回错误({e.code}): {body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"创建发货单异常: {str(e)}", 500)


@router.post("/import-inventory")
def wms_import_inventory(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 WMS 库存批量导入接口（/inventory/batchProcessingImportData）
    入参格式：
    {
      "data": [
        {"itemCode": "...", "locationCode": "...", "qty": 1000,
         "inventoryStatus": 0, "erpCode": "02.04", "deliveryBill": "",
         "totalWeight": 1, "remark": ""}
      ],
      "createdCode": "", "creator": ""
    }
    """
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""

    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先点击获取Token", 400)

    url = f"{base_url.rstrip('/')}/inventory/batchProcessingImportData"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("App", "ADMIN")
    req.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            return ok({
                "result": result,
                "requestUrl": url,
            }, "导入库存成功" if result.get("rt_code") == 0 else result.get("rt_msg", "导入失败"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return fail(f"WMS返回错误({e.code}): {body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"导入库存异常: {str(e)}", 500)


# ===================== 公共工具 =====================

def _wms_headers(token: str) -> dict:
    return {
        "Content-Type": "application/json",
        "App": "ADMIN",
        "Authorization": f"Bearer {token}",
    }


class WmsHttpError(Exception):
    """WMS HTTP 非 2xx 错误"""

    def __init__(self, path: str, status_code: int, body: str):
        self.path = path
        self.status_code = status_code
        self.body = body
        super().__init__(f"{path} HTTP错误({status_code}): {body[:300]}")


def _post_json(base_url: str, token: str, path: str, body: dict, timeout: int = 20):
    """POST JSON 请求 WMS，返回 (url, result-json)"""
    url = f"{base_url.rstrip('/')}{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    for k, v in _wms_headers(token).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return url, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise WmsHttpError(path, e.code, e.read().decode("utf-8", errors="replace"))


def _post_params(base_url: str, token: str, path: str, params: dict, timeout: int = 20):
    """POST 请求 WMS，参数走 query params（itemLabel 的 ^ 会被自动转义）"""
    query = urllib.parse.urlencode(params)
    url = f"{base_url.rstrip('/')}{path}?{query}"
    req = urllib.request.Request(url, method="POST")
    req.add_header("App", "ADMIN")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return url, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise WmsHttpError(path, e.code, e.read().decode("utf-8", errors="replace"))


def _query_inventories(cfg, order_code: str):
    """按单据号查询 wms_inventory，返回 [(id, item_code, qty, inventory_status)]，连接异常抛出"""
    import psycopg2
    conn = psycopg2.connect(
        host=cfg.db_host, port=cfg.db_port, user=cfg.db_user,
        password=cfg.db_password, dbname=cfg.db_name, connect_timeout=8,
    )
    try:
        cur = conn.cursor()
        cur.execute(
            'SELECT id, item_code, qty, inventory_status FROM "public"."wms_inventory" '
            "WHERE related_code = %s ORDER BY id",
            (order_code,),
        )
        rows = cur.fetchall()
        cur.close()
        return rows
    finally:
        conn.close()


def _fmt_qty(q) -> str:
    """数量格式化为标签片段：1000.0->1000，1.5->1.5"""
    s = str(q)
    return s.rstrip("0").rstrip(".") if "." in s else s


def _num(v):
    """整数浮点数转 int，其余保留原值"""
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _build_pagelist_payload(order_code: str) -> dict:
    """构造 /asn/pagelist 按收货通知单号精确查询的入参"""
    return {
        "current": 1,
        "size": 30,
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "收货通知单号",
                "comparisonOperator": "EQ",
                "condition": 1,
                "selectValue": "code",
                "entityObject": {"code": order_code},
                "id": int(time.time() * 1000),
                "options": [
                    {"symboCode": "EQ", "symboDesc": "等于"},
                    {"symboCode": "NE", "symboDesc": "不等于"},
                    {"symboCode": "IS_NULL", "symboDesc": "为空"},
                    {"symboCode": "NOT_NULL", "symboDesc": "不为空"},
                    {"symboCode": "LIKE", "symboDesc": "全模糊"},
                    {"symboCode": "LIKE_LEFT", "symboDesc": "左模糊"},
                    {"symboCode": "LIKE_RIGHT", "symboDesc": "右模糊"},
                ],
                "fieldType": "String",
            }],
        }],
    }


def _extract_pagelist_records(wms_result: dict) -> list:
    """从 /asn/pagelist 响应中提取 records 列表"""
    data = wms_result.get("data")
    if isinstance(data, dict):
        records = data.get("records")
        if isinstance(records, list):
            return records
    records = wms_result.get("records")
    return records if isinstance(records, list) else []


# ===================== 整单收货 =====================

@router.post("/asn-pagelist")
def wms_asn_pagelist(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 WMS 分页查询入库通知单（/asn/pagelist），返回 id"""
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""

    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    url = f"{base_url.rstrip('/')}/asn/pagelist"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    for k, v in _wms_headers(token).items():
        req.add_header(k, v)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            return ok({"result": result, "requestUrl": url}, "查询成功")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return fail(f"WMS返回错误({e.code}): {body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"查询异常: {str(e)}", 500)


@router.post("/receiving-all")
def wms_receiving_all(config_id: int, payload: list, db: Session = Depends(get_db)):
    """调用 WMS 整单收货接口（/asn/receivingAll），入参为 [id] 数组"""
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""

    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    url = f"{base_url.rstrip('/')}/asn/receivingAll"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    for k, v in _wms_headers(token).items():
        req.add_header(k, v)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            return ok({"result": result, "requestUrl": url}, "整单收货成功")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return fail(f"WMS返回错误({e.code}): {body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接WMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"整单收货异常: {str(e)}", 500)


def _receiving_core(base_url: str, token: str, order_code: str, logs: list):
    """整单收货核心流程：pagelist 查 id → receivingAll。
    返回 ("ok", results) | ("error", (http_status, message))
    """
    pagelist_payload = _build_pagelist_payload(order_code)
    logs.append(f"[Step1] 调用 /asn/pagelist 查询入库通知单ID，入参: "
                f"{json.dumps(pagelist_payload, ensure_ascii=False)}")
    try:
        page_url, wms_result = _post_json(base_url, token, "/asn/pagelist", pagelist_payload)
    except WmsHttpError as e:
        return "error", (400, f"[Step1] 查询失败: {e}")
    except Exception as e:
        return "error", (500, f"[Step1] 查询异常: {str(e)}")

    if wms_result.get("rt_code") not in (0, "0"):
        return "error", (400, f"[Step1] /asn/pagelist 返回失败: "
                             f"rt_code={wms_result.get('rt_code')}, rt_msg={wms_result.get('rt_msg')}")

    records = _extract_pagelist_records(wms_result)
    if not records:
        return "error", (400, f"[Step1] 未找到单号={order_code} 对应的入库通知单")

    asn_id = records[0].get("id")
    logs.append(f"[Step1] 查询成功({page_url}): id={asn_id}, code={records[0].get('code', order_code)}")

    receiving_payload = [asn_id]
    logs.append(f"[Step2] 调用 /asn/receivingAll 整单收货，入参: {json.dumps(receiving_payload)}")
    try:
        recv_url, recv_result = _post_json(base_url, token, "/asn/receivingAll", receiving_payload)
    except WmsHttpError as e:
        return "error", (400, f"[Step2] 整单收货HTTP错误: {e}")
    except Exception as e:
        return "error", (500, f"[Step2] 整单收货异常: {str(e)}")

    if recv_result.get("rt_code") not in (0, "0"):
        return "error", (400, f"[Step2] 整单收货失败: rt_code={recv_result.get('rt_code')}, "
                             f"rt_msg={recv_result.get('rt_msg', '')}")
    logs.append(f"[Step2] 整单收货成功({recv_url}): {json.dumps(recv_result, ensure_ascii=False)}")
    return "ok", {"asnId": asn_id, "receivingAll": recv_result}


# ===================== 入库质检 =====================

def _qc_core(cfg, base_url: str, token: str, order_code: str, logs: list,
             no_qc_as_skip: bool = False):
    """入库质检核心流程。
    no_qc_as_skip=True（一键入库场景）时，无需质检返回 ("skip", reason) 而不是错误。
    返回 ("ok", results) | ("skip", reason) | ("error", (http_status, message))
    """
    logs.append(f"[查库] SELECT id,item_code,qty,inventory_status FROM wms_inventory "
                f"WHERE related_code='{order_code}'")
    try:
        all_inventories = _query_inventories(cfg, order_code)
    except Exception as e:
        return "error", (500, f"查询库存失败：{e}")

    logs.append(f"[查库] 命中库存 {len(all_inventories)} 条: {all_inventories}")
    if not all_inventories:
        msg = f"单号 {order_code} 未查询到库存记录，无需质检"
        return ("skip", msg) if no_qc_as_skip else ("error", (400, msg))

    inventories = [r for r in all_inventories if r[3] == 1]
    if not inventories:
        statuses = sorted({r[3] for r in all_inventories})
        msg = f"该单据无需质检（inventory_status={statuses}，均不等于1）"
        return ("skip", msg) if no_qc_as_skip else ("error", (400, msg))

    results = []
    for inv_id, item_code, qty, inv_status in inventories:
        qty_str = _fmt_qty(qty)
        info_label = f"{inv_id}^{item_code}^{qty_str}^1"
        submit_label = f"{inv_id}^{item_code}^{qty_str}^13"
        logs.append(f"[库存{inv_id}] itemLabel(getQcInfo)={info_label}")

        # Step A: getQcInfo
        try:
            info_url, info = _post_json(base_url, token, "/inbound/getQcInfo",
                                        {"itemLabel": info_label, "type": 1})
            logs.append(f"[库存{inv_id}] getQcInfo 响应({info_url}): "
                        f"{json.dumps(info, ensure_ascii=False)}")
            if info.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} getQcInfo 失败: {info.get('rt_msg')}")
            qc_data = info.get("data") or {}
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} getQcInfo HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} getQcInfo 异常: {str(e)}")

        # Step B: 用响应的 qualityDetails 组装 qcDetails
        qc_details = [{
            "qualified": 1,
            "inspectionResult": "",
            "unDescribe": "",
            "autoid": q.get("autoid"),
            "items": q.get("items"),
            "diyStand": q.get("diyStand"),
            "tmethod": q.get("tmethod"),
        } for q in qc_data.get("qualityDetails", [])]

        submit_payload = {
            "isRequire": qc_data.get("isRequire", 1),
            "stationId": 666,
            "itemLabel": submit_label,
            "qcDetails": qc_details,
            "qcResult": 8,
            "unDescribe": "",
            "unReason": 0,
        }
        logs.append(f"[库存{inv_id}] qcSubmit 入参: {json.dumps(submit_payload, ensure_ascii=False)}")

        try:
            submit_url, submit_result = _post_json(base_url, token, "/inbound/qcSubmit", submit_payload)
            logs.append(f"[库存{inv_id}] qcSubmit 响应({submit_url}): "
                        f"{json.dumps(submit_result, ensure_ascii=False)}")
            results.append({
                "inventoryId": inv_id,
                "itemCode": item_code,
                "qty": qty,
                "getQcInfo": info,
                "qcSubmit": submit_result,
            })
            if submit_result.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} qcSubmit 失败: {submit_result.get('rt_msg')}")
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} qcSubmit HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} qcSubmit 异常: {str(e)}")

    return "ok", results


@router.post("/inbound-qc")
def wms_inbound_qc(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """入库质检：按单据号查 wms_inventory（inventory_status=1），
    逐条调用 /inbound/getQcInfo 获取质检项，再调用 /inbound/qcSubmit 提交质检结果。
    入参：{"orderCode": "单据号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 404)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []
    status, value = _qc_core(cfg, base_url, token, order_code, logs)
    if status == "error":
        http_status, message = value
        return fail(message, http_status)
    results = value
    return ok({
        "orderCode": order_code,
        "results": results,
        "logs": logs,
    }, f"入库质检成功，共处理 {len(results)} 条库存")


# ===================== 入库内包 =====================

def _package_core(cfg, base_url: str, token: str, order_code: str, logs: list):
    """入库内包核心流程。
    返回 ("ok", results) | ("error", (http_status, message))
    """
    logs.append(f"[查库] SELECT id,item_code,qty,inventory_status FROM wms_inventory "
                f"WHERE related_code='{order_code}'")
    try:
        inventories = _query_inventories(cfg, order_code)
    except Exception as e:
        return "error", (500, f"查询库存失败：{e}")

    logs.append(f"[查库] 命中库存 {len(inventories)} 条: {inventories}")
    if not inventories:
        return "error", (400, f"单号 {order_code} 未查询到库存记录")

    results = []
    for inv_id, item_code, qty, inv_status in inventories:
        qty_str = _fmt_qty(qty)
        item_label = f"{inv_id}^{item_code}^{qty_str}^0"
        logs.append(f"[库存{inv_id}] inventory_status={inv_status}，itemLabel={item_label}")

        # Step A: getInPackageInfo
        try:
            info_url, info = _post_json(base_url, token, "/inbound/getInPackageInfo",
                                        {"itemLabel": item_label, "type": 2})
            logs.append(f"[库存{inv_id}] getInPackageInfo 响应({info_url}): "
                        f"{json.dumps(info, ensure_ascii=False)}")
            if info.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} getInPackageInfo 失败: {info.get('rt_msg')}")
            pkg_data = info.get("data") or {}
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} getInPackageInfo HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} getInPackageInfo 异常: {str(e)}")

        # Step B: inPackageSubmit，包数/尾数量取上一步响应
        submit_payload = {
            "beException": False,
            "itemLabel": item_label,
            "desc": "",
            "lastNum": _num(pkg_data.get("expectedLastNum", 0)),
            "packNum": _num(pkg_data.get("expectedPackNum", 0)),
            "reason": 0,
            "stationId": 663,
            "isPrint": 1,
        }
        logs.append(f"[库存{inv_id}] inPackageSubmit 入参: "
                    f"{json.dumps(submit_payload, ensure_ascii=False)}")

        try:
            submit_url, submit_result = _post_json(base_url, token,
                                                   "/inbound/inPackageSubmit", submit_payload)
            logs.append(f"[库存{inv_id}] inPackageSubmit 响应({submit_url}): "
                        f"{json.dumps(submit_result, ensure_ascii=False)}")
            results.append({
                "inventoryId": inv_id,
                "itemCode": item_code,
                "qty": qty,
                "inventoryStatus": inv_status,
                "getInPackageInfo": info,
                "inPackageSubmit": submit_result,
            })
            if submit_result.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} inPackageSubmit 失败: {submit_result.get('rt_msg')}")
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} inPackageSubmit HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} inPackageSubmit 异常: {str(e)}")

    return "ok", results


@router.post("/inbound-package")
def wms_inbound_package(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """入库内包：按单据号查 wms_inventory，逐条调用
    /inbound/getInPackageInfo（type=2）获取包装信息，再调用
    /inbound/inPackageSubmit 提交内包。
    入参：{"orderCode": "单据号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 404)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []
    status, value = _package_core(cfg, base_url, token, order_code, logs)
    if status == "error":
        http_status, message = value
        return fail(message, http_status)
    results = value
    return ok({
        "orderCode": order_code,
        "results": results,
        "logs": logs,
    }, f"入库内包成功，共处理 {len(results)} 条库存")


# ===================== RF 上架 =====================

def _putaway_core(cfg, base_url: str, token: str, order_code: str, logs: list):
    """RF上架核心流程：
    /wms/app/getItemByItemLabel（POST，Params 传 itemLabel）获取上架信息，
    再用响应数据回填 /wms/app/putAwayConfirm（POST，Params 传参）。
    返回 ("ok", results) | ("error", (http_status, message))
    """
    logs.append(f"[查库] SELECT id,item_code,qty,inventory_status FROM wms_inventory "
                f"WHERE related_code='{order_code}'")
    try:
        inventories = _query_inventories(cfg, order_code)
    except Exception as e:
        return "error", (500, f"查询库存失败：{e}")

    logs.append(f"[查库] 命中库存 {len(inventories)} 条: {inventories}")
    if not inventories:
        return "error", (400, f"单号 {order_code} 未查询到库存记录")

    results = []
    for inv_id, item_code, qty, inv_status in inventories:
        qty_str = _fmt_qty(qty)
        # 拼接物料标签：id^item_code^qty^0（^ 由 urlencode 自动转义为 %5E）
        item_label = f"{inv_id}^{item_code}^{qty_str}^0"
        logs.append(f"[库存{inv_id}] inventory_status={inv_status}，itemLabel={item_label}")

        # Step A: getItemByItemLabel（Params: itemLabel）
        try:
            info_url, info = _post_params(base_url, token,
                                          "/wms/app/getItemByItemLabel", {"itemLabel": item_label})
            logs.append(f"[库存{inv_id}] getItemByItemLabel 响应({info_url}): "
                        f"{json.dumps(info, ensure_ascii=False)}")
            if info.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} getItemByItemLabel 失败: {info.get('rt_msg')}")
            info_data = info.get("data") or {}
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} getItemByItemLabel HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} getItemByItemLabel 异常: {str(e)}")

        # Step B: putAwayConfirm（Params 由上一步响应回填）
        # 响应字段 recommendLocation 对应入参 locationCode
        confirm_params = {
            "invId": info_data.get("invId", inv_id),
            "qty": info_data.get("qty", qty_str),
            "locationCode": info_data.get("recommendLocation", ""),
            "inventoryType": info_data.get("inventoryType", ""),
        }
        logs.append(f"[库存{inv_id}] putAwayConfirm 入参: "
                    f"{json.dumps(confirm_params, ensure_ascii=False)}")

        try:
            confirm_url, confirm_result = _post_params(base_url, token,
                                                       "/wms/app/putAwayConfirm", confirm_params)
            logs.append(f"[库存{inv_id}] putAwayConfirm 响应({confirm_url}): "
                        f"{json.dumps(confirm_result, ensure_ascii=False)}")
            results.append({
                "inventoryId": inv_id,
                "itemCode": item_code,
                "qty": qty,
                "inventoryStatus": inv_status,
                "getItemByItemLabel": info,
                "putAwayConfirm": confirm_result,
            })
            if confirm_result.get("rt_code") != 0:
                return "error", (400, f"库存 {inv_id} 上架失败: {confirm_result.get('rt_msg')}")
        except WmsHttpError as e:
            return "error", (400, f"库存 {inv_id} putAwayConfirm HTTP错误({e.status_code}): {e.body[:300]}")
        except Exception as e:
            return "error", (500, f"库存 {inv_id} putAwayConfirm 异常: {str(e)}")

    return "ok", results


@router.post("/inbound-putaway")
def wms_inbound_putaway(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """RF上架：按单据号查 wms_inventory，逐条调用
    /wms/app/getItemByItemLabel（POST，Params 传 itemLabel）获取上架信息，
    再用响应数据回填调用 /wms/app/putAwayConfirm（POST，Params 传 invId/qty/locationCode/inventoryType）。
    入参：{"orderCode": "单据号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 404)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []
    status, value = _putaway_core(cfg, base_url, token, order_code, logs)
    if status == "error":
        http_status, message = value
        return fail(message, http_status, {"logs": logs})
    results = value
    return ok({
        "orderCode": order_code,
        "results": results,
        "logs": logs,
    }, f"RF上架成功，共处理 {len(results)} 条库存")


# ===================== 一键入库 =====================

def _dedupe_codes(codes) -> list:
    """去空白、去重并保持顺序"""
    result = []
    seen = set()
    for c in codes or []:
        code = str(c or "").strip()
        if code and code not in seen:
            seen.add(code)
            result.append(code)
    return result


@router.post("/one-click-inbound")
def wms_one_click_inbound(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """一键入库：按弹窗输入的多个收货通知单号循环执行
    整单收货 → 入库质检（无需质检自动跳过）→ 入库内包 → RF上架。
    入参：{"orderCodes": ["单号1", "单号2", ...]}
    """
    order_codes = _dedupe_codes((payload or {}).get("orderCodes"))
    if not order_codes:
        return fail("orderCodes 不能为空", 400)

    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 404)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []
    all_results = []
    success_count = 0

    for idx, order_code in enumerate(order_codes, 1):
        logs.append(f"========== 一键入库 [{idx}/{len(order_codes)}] 单号={order_code} 开始 ==========")
        steps = []
        order_success = True
        order_message = "一键入库成功（整单收货→质检→内包→RF上架）"

        # Step 1: 整单收货
        st, value = _receiving_core(base_url, token, order_code, logs)
        if st == "error":
            http_status, message = value
            logs.append(f"[单号{order_code}] 整单收货失败，终止后续步骤: {message}")
            steps.append({"step": "整单收货", "status": "fail", "message": message})
            all_results.append({
                "orderCode": order_code, "success": False,
                "message": message, "steps": steps,
            })
            continue
        steps.append({"step": "整单收货", "status": "success",
                      "message": f"入库通知单ID={value['asnId']}，收货成功"})

        # Step 2: 入库质检（无需质检自动跳过）
        st, value = _qc_core(cfg, base_url, token, order_code, logs, no_qc_as_skip=True)
        if st == "error":
            http_status, message = value
            logs.append(f"[单号{order_code}] 入库质检失败，终止后续步骤: {message}")
            steps.append({"step": "入库质检", "status": "fail", "message": message})
            all_results.append({
                "orderCode": order_code, "success": False,
                "message": message, "steps": steps,
            })
            continue
        if st == "skip":
            logs.append(f"[单号{order_code}] 入库质检跳过: {value}")
            steps.append({"step": "入库质检", "status": "skip", "message": value})
        else:
            steps.append({"step": "入库质检", "status": "success",
                          "message": f"质检完成，共处理 {len(value)} 条库存"})

        # Step 3: 入库内包
        st, value = _package_core(cfg, base_url, token, order_code, logs)
        if st == "error":
            http_status, message = value
            logs.append(f"[单号{order_code}] 入库内包失败，终止后续步骤: {message}")
            steps.append({"step": "入库内包", "status": "fail", "message": message})
            all_results.append({
                "orderCode": order_code, "success": False,
                "message": message, "steps": steps,
            })
            continue
        steps.append({"step": "入库内包", "status": "success",
                      "message": f"内包完成，共处理 {len(value)} 条库存"})

        # Step 4: RF上架
        st, value = _putaway_core(cfg, base_url, token, order_code, logs)
        if st == "error":
            http_status, message = value
            logs.append(f"[单号{order_code}] RF上架失败: {message}")
            steps.append({"step": "RF上架", "status": "fail", "message": message})
            all_results.append({
                "orderCode": order_code, "success": False,
                "message": message, "steps": steps,
            })
            continue
        steps.append({"step": "RF上架", "status": "success",
                      "message": f"上架完成，共处理 {len(value)} 条库存"})

        logs.append(f"========== 单号={order_code} 一键入库成功 ==========")
        all_results.append({
            "orderCode": order_code, "success": True,
            "message": order_message, "steps": steps,
        })
        success_count += 1

    fail_count = len(order_codes) - success_count
    summary = f"一键入库完成：成功 {success_count} 单" + (f"，失败 {fail_count} 单" if fail_count else "")
    logs.append(f"汇总：共 {len(order_codes)} 单，成功 {success_count} 单，失败 {fail_count} 单")

    return ok({
        "total": len(order_codes),
        "successCount": success_count,
        "failCount": fail_count,
        "results": all_results,
        "logs": logs,
    }, summary)


# ===================== 一键出库 =====================

@router.post("/one-click-outbound")
def wms_one_click_outbound(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """一键出库：按弹窗输入的多个发货通知单号循环执行
    自动分配 → 创建拣货单 → RF拣货 → 出货质检 → 分配承运商 → 复核包装 → 发运交接。
    单据间相互独立，部分失败不影响其余单。
    入参：{"orderCodes": ["单号1", "单号2", ...]}
    """
    order_codes = _dedupe_codes((payload or {}).get("orderCodes"))
    if not order_codes:
        return fail("orderCodes 不能为空", 400)

    logs = []
    all_results = []
    success_count = 0

    # 7 个出库步骤：直接复用同模块的路由函数（均为普通 Python 函数）
    # 每个函数签名 (config_id, payload/body, db)，返回 {"code": 0/非0, "message", "data"}
    step_defs = [
        ("自动分配", wms_auto_allocate, {"orderCode": ""}),
        ("创建拣货单", wms_create_pick_task, {"orderCode": ""}),
        ("RF拣货", wms_rf_pick, {"orderCode": ""}),
        ("出货质检", wms_qc_check, {"orderCode": ""}),
        ("分配承运商", allocate_carrier, {"orderCode": ""}),
        ("复核包装", recheck_packaging, {"orderCode": ""}),
        ("发运交接", delivery_handover, {"orderCode": ""}),
    ]

    for idx, order_code in enumerate(order_codes, 1):
        logs.append(f"========== 一键出库 [{idx}/{len(order_codes)}] 单号={order_code} 开始 ==========")
        steps = []
        order_success = True
        order_message = "一键出库成功（自动分配→创建拣货单→RF拣货→出货质检→分配承运商→复核包装→发运交接）"

        for step_name, fn, step_payload_tpl in step_defs:
            step_payload = dict(step_payload_tpl)
            step_payload["orderCode"] = order_code
            # 发运交接步骤：自动生成码盘号 MP+YYYYMMDD+3位序号，避免"码盘号不能为空"
            if step_name == "发运交接":
                ymd = time.strftime("%Y%m%d", time.localtime(time.time()))
                pallet_no = f"MP{ymd}{idx:03d}"
                step_payload["palletNo"] = pallet_no
                logs.append(f"--- [{order_code}] 步骤: {step_name}（自动生成码盘号 {pallet_no}）---")
            else:
                logs.append(f"--- [{order_code}] 步骤: {step_name} ---")
            try:
                # 用位置参数调用，兼容 payload/body 两种形参命名
                r = fn(config_id, step_payload, db)
            except Exception as e:
                msg = f"{step_name}异常: {str(e)}"
                logs.append(f"[{order_code}] {msg}")
                steps.append({"step": step_name, "status": "fail", "message": msg})
                order_success = False
                break

            # r = {"code": 0/非0, "message": ..., "data": {..., "logs": [...]}}
            if r.get("code") not in (0, "0"):
                msg = r.get("message") or f"{step_name}失败"
                logs.append(f"[{order_code}] {step_name}失败: {msg}")
                steps.append({"step": step_name, "status": "fail", "message": msg})
                order_success = False
                break

            steps.append({"step": step_name, "status": "success",
                          "message": r.get("message", "ok")})
            # 合并该步骤内部的 logs
            step_logs = (r.get("data") or {}).get("logs") or []
            for line in step_logs:
                logs.append(f"  [{step_name}] {line}")

        if order_success:
            logs.append(f"========== 单号={order_code} 一键出库成功 ==========")
            all_results.append({
                "orderCode": order_code, "success": True,
                "message": order_message, "steps": steps,
            })
            success_count += 1
        else:
            last_msg = steps[-1].get("message", "失败") if steps else "失败"
            all_results.append({
                "orderCode": order_code, "success": False,
                "message": last_msg, "steps": steps,
            })

    fail_count = len(order_codes) - success_count
    summary = f"一键出库完成：成功 {success_count} 单" + (f"，失败 {fail_count} 单" if fail_count else "")
    logs.append(f"汇总：共 {len(order_codes)} 单，成功 {success_count} 单，失败 {fail_count} 单")

    return ok({
        "total": len(order_codes),
        "successCount": success_count,
        "failCount": fail_count,
        "results": all_results,
        "logs": logs,
    }, summary)


# ===================== 批量查询入库单 =====================

# 入库通知单状态映射（wms_asn.status）
ASN_STATUS_MAP = {
    0: "待收货",
    1: "已收货",
    2: "已完成",
    3: "已取消",
}


@router.post("/query-asn-batch")
def wms_query_asn_batch(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """按多个收货通知单号循环调用 /asn/pagelist 查询，
    返回 code / status / sumQty / typeName 等信息。
    入参：{"orderCodes": ["单号1", "单号2", ...]}
    """
    order_codes = _dedupe_codes((payload or {}).get("orderCodes"))
    if not order_codes:
        return fail("orderCodes 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    items = []
    logs = []
    hit_count = 0
    for code in order_codes:
        pagelist_payload = _build_pagelist_payload(code)
        try:
            _, wms_result = _post_json(base_url, token, "/asn/pagelist", pagelist_payload)
        except WmsHttpError as e:
            logs.append(f"[查询] 单号={code} HTTP错误({e.status_code}): {e.body[:200]}")
            items.append({"code": code, "found": False, "message": f"查询失败: HTTP {e.status_code}"})
            continue
        except Exception as e:
            logs.append(f"[查询] 单号={code} 异常: {str(e)}")
            items.append({"code": code, "found": False, "message": f"查询异常: {str(e)}"})
            continue

        if wms_result.get("rt_code") not in (0, "0"):
            logs.append(f"[查询] 单号={code} rt_code={wms_result.get('rt_code')}, "
                        f"rt_msg={wms_result.get('rt_msg')}")
            items.append({"code": code, "found": False,
                          "message": wms_result.get("rt_msg") or "WMS返回失败"})
            continue

        records = _extract_pagelist_records(wms_result)
        if not records:
            logs.append(f"[查询] 单号={code} 未查询到记录")
            items.append({"code": code, "found": False, "message": "未查询到入库通知单"})
            continue

        rec = records[0]
        raw_status = rec.get("status")
        status_name = ASN_STATUS_MAP.get(raw_status, f"未知({raw_status})")
        item = {
            "code": rec.get("code", code),
            "found": True,
            "id": rec.get("id"),
            "status": raw_status,
            "statusName": status_name,
            "sumQty": _num(rec.get("sumQty")),
            "typeName": rec.get("typeName", ""),
            "receiptQty": _num(rec.get("receiptQty")),
            "putawayQty": _num(rec.get("putawayQty")),
            "supplierShort": rec.get("supplierShort", ""),
            "warehouseName": rec.get("warehouseName", ""),
            "createDate": rec.get("createDate", ""),
        }
        items.append(item)
        hit_count += 1
        logs.append(f"[查询] 单号={code} 命中: status={raw_status}({status_name}), "
                    f"sumQty={item['sumQty']}, typeName={item['typeName']}")

    return ok({
        "items": items,
        "total": len(items),
        "hitCount": hit_count,
        "logs": logs,
    }, f"查询完成：共 {len(items)} 单，命中 {hit_count} 单")


# ===================== 批量查询库存 =====================

def _build_pickticket_eq_pagelist_payload(order_code: str) -> dict:
    """构造 /pickTicket/pagelist 按发货通知单号精确查询（EQ）的入参"""
    return {
        "current": 1,
        "size": 30,
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "发货通知单号",
                "comparisonOperator": "EQ",
                "condition": 1,
                "selectValue": "code",
                "entityObject": {"code": order_code},
                "id": int(time.time() * 1000),
                "options": [
                    {"symboCode": "EQ", "symboDesc": "等于"},
                    {"symboCode": "NE", "symboDesc": "不等于"},
                    {"symboCode": "IS_NULL", "symboDesc": "为空"},
                    {"symboCode": "NOT_NULL", "symboDesc": "不为空"},
                    {"symboCode": "LIKE", "symboDesc": "全模糊"},
                    {"symboCode": "LIKE_LEFT", "symboDesc": "左模糊"},
                    {"symboCode": "LIKE_RIGHT", "symboDesc": "右模糊"},
                ],
                "fieldType": "String",
            }],
        }],
    }


# 发货通知单状态映射（wms_pick_ticket.status）
PICK_TICKET_STATUS_MAP = {
    0: "打开",
    1: "生效",
    2: "待分配",
    3: "部分分配",
    4: "已分配",
    5: "取消",
}


# 是否创建作业单 beCreateMoveDoc（字符串 true/false → 是/否）
def _map_bool_cn(v):
    if v is None or v == "":
        return "否"
    if v is True or v == 1 or str(v).lower() == "true":
        return "是"
    return "否"


# 各阶段状态映射（数字 → 中文，空值默认 0）
JOB_STATUS_MAP = {0: "待作业", 1: "部分作业", 2: "作业完成"}
QC_STATUS_MAP = {0: "待质检", 1: "部分质检", 2: "质检完成"}
BINNING_STATUS_MAP = {0: "待装箱", 1: "部分装箱", 2: "装箱完成"}
CODE_DISK_STATUS_MAP = {0: "待码盘", 1: "部分码盘", 2: "码盘完成"}
ASSOCIATE_STATUS_MAP = {0: "待交接", 1: "部分交接", 2: "交接完成"}


def _map_status_cn(rec, status_map, *keys):
    """从 rec 按 keys 顺序取状态值，空值默认 0，再映射为中文"""
    raw = None
    for k in keys:
        if k in rec and rec[k] is not None and rec[k] != "":
            raw = rec[k]
            break
    if raw is None or raw == "":
        raw = 0
    try:
        raw_int = int(raw)
    except (ValueError, TypeError):
        return str(raw)
    return status_map.get(raw_int, f"未知({raw})")


@router.post("/query-pickticket-batch")
def wms_query_pickticket_batch(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """按多个发货通知单号循环调用 /pickTicket/pagelist（EQ 精确查询），
    返回发货通知单号、状态、是否创建作业单、作业/质检/装箱/码盘/交接状态。
    入参：{"orderCodes": ["单号1", "单号2", ...]}
    """
    order_codes = _dedupe_codes((payload or {}).get("orderCodes"))
    if not order_codes:
        return fail("orderCodes 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    items = []
    logs = []
    hit_count = 0
    for code in order_codes:
        pagelist_payload = _build_pickticket_eq_pagelist_payload(code)
        try:
            _, wms_result = _post_json(base_url, token, "/pickTicket/pagelist", pagelist_payload)
        except WmsHttpError as e:
            logs.append(f"[查询] 单号={code} HTTP错误({e.status_code}): {e.body[:200]}")
            items.append({"code": code, "found": False, "message": f"查询失败: HTTP {e.status_code}"})
            continue
        except Exception as e:
            logs.append(f"[查询] 单号={code} 异常: {str(e)}")
            items.append({"code": code, "found": False, "message": f"查询异常: {str(e)}"})
            continue

        if wms_result.get("rt_code") not in (0, "0"):
            logs.append(f"[查询] 单号={code} rt_code={wms_result.get('rt_code')}, "
                        f"rt_msg={wms_result.get('rt_msg')}")
            items.append({"code": code, "found": False,
                          "message": wms_result.get("rt_msg") or "WMS返回失败"})
            continue

        records = _extract_pagelist_records(wms_result)
        if not records:
            logs.append(f"[查询] 单号={code} 未查询到记录")
            items.append({"code": code, "found": False, "message": "未查询到发货通知单"})
            continue

        rec = records[0]
        raw_status = rec.get("status")
        # status 空值默认 0
        if raw_status is None or raw_status == "":
            raw_status = 0
        try:
            status_int = int(raw_status)
        except (ValueError, TypeError):
            status_int = raw_status
        status_name = PICK_TICKET_STATUS_MAP.get(status_int, f"未知({raw_status})")
        item = {
            "code": rec.get("code", code),
            "found": True,
            "id": rec.get("id"),
            "status": raw_status,
            "statusName": status_name,
            # 是否创建作业单 + 各阶段状态：WMS 实际返回驼峰字段名 + 空值默认0 + 中文映射
            "beCreateMoveDoc": _map_bool_cn(_first_non_null(
                rec, "beCreateMoveDoc", "isCreatedJob", "hasJob", "jobCreated")),
            "jobStatus": _map_status_cn(rec, JOB_STATUS_MAP,
                                        "jobStatus", "jobstatus", "pickTaskStatus"),
            "qualityStatus": _map_status_cn(rec, QC_STATUS_MAP,
                                             "qualityStatus", "quality_status", "qcStatus"),
            "binningStatus": _map_status_cn(rec, BINNING_STATUS_MAP,
                                            "binningStatus", "binning_status",
                                            "packStatus", "boxingStatus"),
            "codeDiskStatus": _map_status_cn(rec, CODE_DISK_STATUS_MAP,
                                             "codeDiskStatus", "code_disk_status",
                                             "palletStatus", "palletizingStatus"),
            "associateStatus": _map_status_cn(rec, ASSOCIATE_STATUS_MAP,
                                              "logisticsStatus", "associateStatus",
                                              "associate_status", "handoverStatus"),
            "raw": rec,
        }
        items.append(item)
        hit_count += 1
        logs.append(f"[查询] 单号={code} 命中: status={raw_status}({status_name})")

    return ok({
        "items": items,
        "total": len(items),
        "hitCount": hit_count,
        "logs": logs,
    }, f"查询完成：共 {len(items)} 单，命中 {hit_count} 单")


# ===================== 作业查询（发货通知单号/拣货单号） =====================

@router.post("/query-pick-task")
def wms_query_pick_task(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """根据发货通知单号或拣货单号查询关联关系
    SQL: select a.code, b.code from wms_pick_ticket a
         left join wms_pick_task b on a.id = b.pick_ticket_id
         where a.code = ? or b.code = ?
    入参：{"code": "DGXCPICK26093000017"}（发货通知单号或拣货单号均可）
    返回：{"pickTicketCode": "a.code", "pickTaskCode": "b.code"}
    """
    code = ((payload or {}).get("code") or "").strip()
    if not code:
        return fail("查询码不能为空", 400)

    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return fail("环境配置不存在", 400)
    if cfg.db_type != "postgresql":
        return fail(f"暂不支持的数据库类型：{cfg.db_type}", 400)

    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT a.code, b.code FROM "public"."wms_pick_ticket" a '
            'LEFT JOIN "public"."wms_pick_task" b ON a.id = b.pick_ticket_id '
            'WHERE a.code = %s OR b.code = %s '
            'ORDER BY b.id NULLS LAST LIMIT 5',
            (code, code),
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
    except Exception as e:
        return fail(f"SQL查询失败：{e}", 500)

    if not rows:
        return fail(f"未查询到 '{code}' 对应的发货通知单或拣货单", 404)

    # 取第一条匹配记录（a.code 为发货通知单号，b.code 为拣货单号，可能为 None）
    pick_ticket_code = rows[0][0] or ""
    pick_task_code = rows[0][1] or "" if len(rows[0]) > 1 else ""

    return ok({
        "pickTicketCode": pick_ticket_code,
        "pickTaskCode": pick_task_code,
        "raw": [list(r) for r in rows],
    }, "作业查询成功")


def _first_non_null(rec: dict, *keys):
    """从 rec 中按顺序取第一个非 None 的字段值"""
    for k in keys:
        if k in rec and rec[k] is not None:
            return rec[k]
    return None


def _status_name(rec: dict, *keys):
    """从 rec 中按顺序取状态字段的值（返回原始值，前端自行渲染）"""
    for k in keys:
        if k in rec and rec[k] is not None:
            return rec[k]
    return None


def _build_inventory_pagelist_payload(item_code: str) -> dict:
    """构造 /inventory/pagelist 按物料编码精确查询的入参"""
    return {
        "current": 1,
        "size": 30,
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "物料编码",
                "comparisonOperator": "EQ",
                "condition": 1,
                "selectValue": "itemCode",
                "entityObject": {"itemCode": item_code},
                "id": int(time.time() * 1000),
                "options": [
                    {"symboCode": "EQ", "symboDesc": "等于"},
                    {"symboCode": "NE", "symboDesc": "不等于"},
                    {"symboCode": "IS_NULL", "symboDesc": "为空"},
                    {"symboCode": "NOT_NULL", "symboDesc": "不为空"},
                    {"symboCode": "LIKE", "symboDesc": "全模糊"},
                    {"symboCode": "LIKE_LEFT", "symboDesc": "左模糊"},
                    {"symboCode": "LIKE_RIGHT", "symboDesc": "右模糊"},
                ],
                "fieldType": "String",
            }],
        }],
    }


@router.post("/query-inventory-batch")
def wms_query_inventory_batch(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """按多个物料编码循环调用 /inventory/pagelist 查询，
    返回 itemCode / qty / erpCode / locationCode / itemLabel。
    入参：{"itemCodes": ["编码1", "编码2", ...]}
    """
    item_codes = _dedupe_codes((payload or {}).get("itemCodes"))
    if not item_codes:
        return fail("itemCodes 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    items = []
    logs = []
    hit_count = 0
    for code in item_codes:
        pagelist_payload = _build_inventory_pagelist_payload(code)
        try:
            _, wms_result = _post_json(base_url, token, "/inventory/pagelist", pagelist_payload)
        except WmsHttpError as e:
            logs.append(f"[查询] 物料={code} HTTP错误({e.status_code}): {e.body[:200]}")
            items.append({"itemCode": code, "found": False, "message": f"查询失败: HTTP {e.status_code}"})
            continue
        except Exception as e:
            logs.append(f"[查询] 物料={code} 异常: {str(e)}")
            items.append({"itemCode": code, "found": False, "message": f"查询异常: {str(e)}"})
            continue

        if wms_result.get("rt_code") not in (0, "0"):
            logs.append(f"[查询] 物料={code} rt_code={wms_result.get('rt_code')}, "
                        f"rt_msg={wms_result.get('rt_msg')}")
            items.append({"itemCode": code, "found": False,
                          "message": wms_result.get("rt_msg") or "WMS返回失败"})
            continue

        records = _extract_pagelist_records(wms_result)
        if not records:
            logs.append(f"[查询] 物料={code} 未查询到记录")
            items.append({"itemCode": code, "found": False, "message": "未查询到库存记录"})
            continue

        # 一个物料可能对应多条库存记录，全部返回
        for rec in records:
            item = {
                "itemCode": rec.get("itemCode", code),
                "found": True,
                "qty": _num(rec.get("qty")),
                "erpCode": rec.get("erpCode", ""),
                "locationCode": rec.get("locationCode", ""),
                "itemLabel": rec.get("itemLabel", ""),
                "inventoryStatus": rec.get("inventoryStatus"),
                "warehouseCode": rec.get("warehouseCode", ""),
            }
            items.append(item)
            hit_count += 1
        logs.append(f"[查询] 物料={code} 命中 {len(records)} 条库存记录")

    return ok({
        "items": items,
        "total": len(items),
        "hitCount": hit_count,
        "logs": logs,
    }, f"查询完成：共 {len(item_codes)} 个物料，命中 {hit_count} 条库存")


# ===================== 自动分配（出库） =====================

def _build_pickticket_pagelist_payload(order_code: str) -> dict:
    """构造 /pickTicket/pagelist 按发货通知单号模糊查询的入参"""
    return {
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "发货通知单号",
                "comparisonOperator": "LIKE",
                "condition": 1,
                "selectValue": "code",
                "entityObject": {"code": order_code},
                "id": int(time.time() * 1000),
                "options": [
                    {"symboCode": "EQ", "symboDesc": "等于"},
                    {"symboCode": "NE", "symboDesc": "不等于"},
                    {"symboCode": "IS_NULL", "symboDesc": "为空"},
                    {"symboCode": "NOT_NULL", "symboDesc": "不为空"},
                    {"symboCode": "LIKE", "symboDesc": "全模糊"},
                    {"symboCode": "LIKE_LEFT", "symboDesc": "左模糊"},
                    {"symboCode": "LIKE_RIGHT", "symboDesc": "右模糊"},
                ],
                "fieldType": "String",
            }],
        }],
        "current": 1,
        "size": 30,
        "sorts": [],
    }


def _build_pickticket_detail_payload(pick_ticket_id) -> dict:
    """构造 /pickTicketDetail/pagelist 按发货单主表ID查询明细的入参"""
    return {
        "current": 1,
        "size": 200,
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "pickTicketId",
                "comparisonOperator": "EQ",
                "condition": 1,
                "selectValue": "pickTicketId",
                "entityObject": {"pickTicketId": pick_ticket_id},
                "id": int(time.time() * 1000),
                "options": [],
                "fieldType": "String",
            }],
        }],
        "sorts": [],
    }


# 加库存时无可用库位的兜底库位（逻辑仓 02.04 的默认库位）
DEFAULT_ADD_LOCATION = "LS0004"


def _qualified_inventory(records: list, erp_code: str):
    """统计指定逻辑仓内合格(inventoryStatus=0)且 qty>0 的库存可用总量，
    同时收集该逻辑仓内出现过的物理库位（用于无合格库存时复用合法库位加库存）。
    返回 (合格可用总量, 库位列表)
    """
    total = 0.0
    locations = []
    for r in records:
        if str(r.get("erpCode", "")) != str(erp_code):
            continue
        try:
            q = float(r.get("qty") or 0)
        except (TypeError, ValueError):
            q = 0.0
        loc = r.get("locationCode")
        if q > 0 and loc and loc not in locations:
            locations.append(loc)
        if q > 0 and r.get("inventoryStatus") == 0:
            total += q
    return total, locations


def _add_inventory_rows(base_url: str, token: str, rows: list, timeout: int = 30):
    """调用 /inventory/batchProcessingImportData 加库存。
    rows: [{"itemCode","locationCode","qty","erpCode"}]
    """
    data_rows = [{
        "itemCode": r["itemCode"],
        "locationCode": r["locationCode"],
        "qty": r["qty"],
        "inventoryStatus": 0,
        "erpCode": r["erpCode"],
        "deliveryBill": "",
        "totalWeight": 1,
        "remark": r.get("remark", ""),
    } for r in rows]
    return _post_json(
        base_url, token, "/inventory/batchProcessingImportData",
        {"data": data_rows, "createdCode": "", "creator": ""}, timeout=timeout,
    )


@router.post("/auto-allocate")
def wms_auto_allocate(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """自动分配（出库）：
    1. 调用 /pickTicket/pagelist 模糊查询发货通知单号
    2. 若 status=4 → 已自动分配成功，无需重新分配
    3. 若 status=1 → 逐明细调用 /inventory/pagelist 校验库存：
       - 有合格库存：直接进入下一步
       - 无合格库存：按明细的 物料/数量/库位/逻辑仓 调用
         /inventory/batchProcessingImportData 补足库存
       全部明细库存就绪后，调用 /pickTicket/autoAllocation，入参 [id]
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []

    # Step 1: /pickTicket/pagelist 查询发货通知单
    logs.append(f"[Step1] 调用 /pickTicket/pagelist，code LIKE '{order_code}'")
    try:
        _, wms_result = _post_json(
            base_url, token, "/pickTicket/pagelist",
            _build_pickticket_pagelist_payload(order_code),
        )
    except WmsHttpError as e:
        return fail(f"[Step1] 查询失败: {e}", 400)
    except Exception as e:
        return fail(f"[Step1] 查询异常: {str(e)}", 500)

    if wms_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step1] /pickTicket/pagelist 返回失败: rt_code={wms_result.get('rt_code')}, "
                    f"rt_msg={wms_result.get('rt_msg')}", 400)

    records = _extract_pagelist_records(wms_result)
    if not records:
        return fail(f"[Step1] 未找到发货通知单号包含 '{order_code}' 的记录", 400)

    rec = records[0]
    pt_id = rec.get("id")
    pt_status = rec.get("status")
    logs.append(f"[Step1] 查询成功: id={pt_id}, code={rec.get('code')}, status={pt_status}")

    # status=4 → 已自动分配成功
    if pt_status == 4:
        logs.append("单据 status=4，已自动分配成功，无需重新分配")
        return ok({
            "orderCode": order_code,
            "pickTicketId": pt_id,
            "status": pt_status,
            "skipped": True,
            "message": "单据已自动分配成功，无需重新分配",
            "logs": logs,
        }, "单据已自动分配成功，无需重新分配")

    # 仅处理待分配 status=1
    if pt_status != 1:
        msg = f"单据状态 status={pt_status}，自动分配仅支持待分配(1)或已分配(4)，当前状态不处理"
        logs.append(msg)
        return fail(msg, 400, {"logs": logs, "pickTicketId": pt_id})

    # Step 2: 查询发货单明细
    logs.append(f"[Step2] 调用 /pickTicketDetail/pagelist，pickTicketId={pt_id}")
    try:
        _, detail_result = _post_json(
            base_url, token, "/pickTicketDetail/pagelist",
            _build_pickticket_detail_payload(pt_id),
        )
    except WmsHttpError as e:
        return fail(f"[Step2] 查询明细失败: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] 查询明细异常: {str(e)}", 500, {"logs": logs})

    if detail_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step2] /pickTicketDetail/pagelist 返回失败: "
                    f"rt_code={detail_result.get('rt_code')}, rt_msg={detail_result.get('rt_msg')}",
                    400, {"logs": logs})

    details = _extract_pagelist_records(detail_result)
    if not details:
        return fail("[Step2] 发货单无明细数据，无法自动分配", 400, {"logs": logs})
    logs.append(f"[Step2] 发货单共 {len(details)} 条明细")

    # Step 3: 逐明细校验库存，无合格库存则补库存
    inv_cache = {}          # itemCode -> inventory records（同一物料只查一次）
    lack_rows = []          # 待补库存
    for idx, d in enumerate(details, start=1):
        item_code = d.get("itemCode")
        erp_code = d.get("warehouseCode", "")
        try:
            required_qty = float(d.get("modifyQty") or d.get("baseQty") or 0)
        except (TypeError, ValueError):
            required_qty = 0.0

        if not item_code:
            return fail(f"[Step3] 第{idx}行明细缺少物料编码(itemCode)", 400, {"logs": logs})

        if item_code not in inv_cache:
            try:
                _, inv_res = _post_json(
                    base_url, token, "/inventory/pagelist",
                    _build_inventory_pagelist_payload(item_code),
                )
                inv_cache[item_code] = (_extract_pagelist_records(inv_res)
                                        if inv_res.get("rt_code") in (0, "0") else [])
            except Exception as e:
                return fail(f"[Step3] 查询物料 {item_code} 库存异常: {str(e)}", 500, {"logs": logs})

        inv_records = inv_cache[item_code]
        avail_qty, locs = _qualified_inventory(inv_records, erp_code)
        logs.append(f"[Step3] 明细{idx} 物料={item_code}，需求数量={_fmt_qty(required_qty)}，"
                    f"逻辑仓={erp_code}，合格可用库存={_fmt_qty(avail_qty)}")

        if avail_qty > 0:
            logs.append(f"[Step3] 物料 {item_code} 有合格库存，无需补库存")
            continue

        # 无合格库存 → 解析库位：优先同逻辑仓已存在库位 → 同物料任意库位 → 兜底库位
        loc = locs[0] if locs else None
        if not loc:
            for r in inv_records:
                if r.get("locationCode"):
                    loc = r.get("locationCode")
                    break
        if not loc:
            loc = DEFAULT_ADD_LOCATION
            logs.append(f"[Step3] 物料 {item_code} 无任何库存库位记录，使用兜底库位 {loc}")

        add_qty = required_qty if required_qty > 0 else 1
        lack_rows.append({
            "itemCode": item_code,
            "locationCode": loc,
            "qty": _num(add_qty),
            "erpCode": erp_code,
            "remark": f"自动分配补库存-{order_code}",
        })
        logs.append(f"[Step3] 物料 {item_code} 无合格库存，需补库存: 库位={loc}, "
                    f"数量={_fmt_qty(add_qty)}, 逻辑仓={erp_code}")

    # 统一调用加库存接口
    if lack_rows:
        logs.append(f"[Step4] 共 {len(lack_rows)} 个物料需补库存，调用 /inventory/batchProcessingImportData")
        try:
            _, add_res = _add_inventory_rows(base_url, token, lack_rows)
        except WmsHttpError as e:
            return fail(f"[Step4] 补库存失败: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step4] 补库存异常: {str(e)}", 500, {"logs": logs})

        logs.append(f"[Step4] 补库存响应: rt_code={add_res.get('rt_code')}, rt_msg={add_res.get('rt_msg')}")
        if add_res.get("rt_code") not in (0, "0"):
            return fail(f"[Step4] 补库存失败: rt_code={add_res.get('rt_code')}, "
                        f"rt_msg={add_res.get('rt_msg')}", 400, {"logs": logs})
        logs.append("[Step4] 补库存成功")
    else:
        logs.append("[Step4] 全部明细库存充足，跳过补库存")

    # Step 5: 调用自动分配
    logs.append(f"[Step5] 调用 /pickTicket/autoAllocation，入参: [{pt_id}]")
    try:
        _, alloc_result = _post_json(base_url, token, "/pickTicket/autoAllocation", [pt_id])
    except WmsHttpError as e:
        return fail(f"[Step5] autoAllocation HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step5] autoAllocation 异常: {str(e)}", 500, {"logs": logs})

    logs.append(f"[Step5] autoAllocation 响应: rt_code={alloc_result.get('rt_code')}, "
                f"rt_msg={alloc_result.get('rt_msg')}")
    if alloc_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step5] 自动分配失败: rt_code={alloc_result.get('rt_code')}, "
                    f"rt_msg={alloc_result.get('rt_msg')}", 400, {"logs": logs})

    msg = "自动分配成功（已补库存）" if lack_rows else "自动分配成功"
    return ok({
        "orderCode": order_code,
        "pickTicketId": pt_id,
        "status": pt_status,
        "addedInventory": lack_rows,
        "autoAllocation": alloc_result,
        "message": msg,
        "logs": logs,
    }, msg)


# ===================== 创建拣货单（出库） =====================

@router.post("/create-pick-task")
def wms_create_pick_task(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """创建拣货单（出库）：
    1. 调用 /pickTicket/pagelist 模糊查询发货通知单号
    2. 若 beCreateMoveDoc=true → 拣货单已创建，无需重复创建
    3. 否则将返回的 id 作为入参，调用 /pickTicket/createPickTask，入参 [id]
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []

    # Step 1: /pickTicket/pagelist 查询发货通知单
    logs.append(f"[Step1] 调用 /pickTicket/pagelist，code LIKE '{order_code}'")
    try:
        _, wms_result = _post_json(
            base_url, token, "/pickTicket/pagelist",
            _build_pickticket_pagelist_payload(order_code),
        )
    except WmsHttpError as e:
        return fail(f"[Step1] 查询失败: {e}", 400)
    except Exception as e:
        return fail(f"[Step1] 查询异常: {str(e)}", 500)

    if wms_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step1] /pickTicket/pagelist 返回失败: rt_code={wms_result.get('rt_code')}, "
                    f"rt_msg={wms_result.get('rt_msg')}", 400)

    records = _extract_pagelist_records(wms_result)
    if not records:
        return fail(f"[Step1] 未找到发货通知单号包含 '{order_code}' 的记录", 400)

    rec = records[0]
    pt_id = rec.get("id")
    be_create_move = rec.get("beCreateMoveDoc")
    logs.append(f"[Step1] 查询成功: id={pt_id}, code={rec.get('code')}, status={rec.get('status')}, "
                f"beCreateMoveDoc={be_create_move}")

    # Step 2: beCreateMoveDoc=true → 拣货单已存在
    if be_create_move is True or be_create_move == "true" or be_create_move == 1:
        logs.append("beCreateMoveDoc=true，拣货单已创建，无需重复创建")
        return ok({
            "orderCode": order_code,
            "pickTicketId": pt_id,
            "beCreateMoveDoc": True,
            "skipped": True,
            "message": "创建拣货单已创建，无需重复创建",
            "logs": logs,
        }, "创建拣货单已创建，无需重复创建")

    # Step 3: 调用 createPickTask
    logs.append(f"[Step2] 调用 /pickTicket/createPickTask，入参: [{pt_id}]")
    try:
        _, task_result = _post_json(base_url, token, "/pickTicket/createPickTask", [pt_id])
    except WmsHttpError as e:
        return fail(f"[Step2] createPickTask HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] createPickTask 异常: {str(e)}", 500, {"logs": logs})

    logs.append(f"[Step2] createPickTask 响应: rt_code={task_result.get('rt_code')}, "
                f"rt_msg={task_result.get('rt_msg')}")
    if task_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step2] 创建拣货单失败: rt_code={task_result.get('rt_code')}, "
                    f"rt_msg={task_result.get('rt_msg')}", 400, {"logs": logs})

    return ok({
        "orderCode": order_code,
        "pickTicketId": pt_id,
        "createPickTask": task_result,
        "message": "创建拣货单成功",
        "logs": logs,
    }, "创建拣货单成功")


# ===================== 打印拣货单（出库） =====================

def _build_picktask_pagelist_payload(order_code: str) -> dict:
    """构造 /pickTask/pagelist 按发货通知单号模糊查询拣货任务的入参"""
    return {
        "conditions": [{
            "condition": 0,
            "conditions": [{
                "label": "发货通知单号",
                "comparisonOperator": "LIKE",
                "condition": 1,
                "selectValue": "pickTicketCode",
                "entityObject": {"pickTicketCode": order_code},
                "id": int(time.time() * 1000),
                "options": [
                    {"symboCode": "EQ", "symboDesc": "等于"},
                    {"symboCode": "NE", "symboDesc": "不等于"},
                    {"symboCode": "IS_NULL", "symboDesc": "为空"},
                    {"symboCode": "NOT_NULL", "symboDesc": "不为空"},
                    {"symboCode": "LIKE", "symboDesc": "全模糊"},
                    {"symboCode": "LIKE_LEFT", "symboDesc": "左模糊"},
                    {"symboCode": "LIKE_RIGHT", "symboDesc": "右模糊"},
                ],
                "fieldType": "String",
            }],
        }],
        "current": 1,
        "size": 30,
        "sorts": [],
    }


def _fetch_pick_task(base_url: str, token: str, order_code: str, logs: list):
    """调用 /pickTask/pagelist 查询拣货任务，返回 (task_id, 错误响应或None)"""
    logs.append(f"调用 /pickTask/pagelist，pickTicketCode LIKE '{order_code}'")
    try:
        _, wms_result = _post_json(
            base_url, token, "/pickTask/pagelist",
            _build_picktask_pagelist_payload(order_code),
        )
    except WmsHttpError as e:
        return None, fail(f"查询拣货任务失败: {e}", 400, {"logs": logs})
    except Exception as e:
        return None, fail(f"查询拣货任务异常: {str(e)}", 500, {"logs": logs})

    if wms_result.get("rt_code") not in (0, "0"):
        return None, fail(f"/pickTask/pagelist 返回失败: rt_code={wms_result.get('rt_code')}, "
                          f"rt_msg={wms_result.get('rt_msg')}", 400, {"logs": logs})

    records = _extract_pagelist_records(wms_result)
    if not records:
        return None, fail(f"未找到发货通知单号包含 '{order_code}' 的拣货任务", 400, {"logs": logs})

    task_id = records[0].get("id")
    logs.append(f"查询成功: 拣货任务id={task_id}")
    return task_id, None


@router.post("/print-pick-task")
def wms_print_pick_task(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """打印拣货单（出库）：
    1. 调用 /pickTask/pagelist 按 pickTicketCode 模糊查询拣货任务
    2. 将返回的 id 作为入参，调用 /pickTask/printPickTask，入参 [id]
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []
    task_id, err = _fetch_pick_task(base_url, token, order_code, logs)
    if err:
        return err

    # Step 2: 调用打印拣货单
    logs.append(f"调用 /pickTask/printPickTask，入参: [{task_id}]")
    try:
        _, print_result = _post_json(base_url, token, "/pickTask/printPickTask", [task_id])
    except WmsHttpError as e:
        return fail(f"printPickTask HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"printPickTask 异常: {str(e)}", 500, {"logs": logs})

    logs.append(f"printPickTask 响应: rt_code={print_result.get('rt_code')}, "
                f"rt_msg={print_result.get('rt_msg')}")
    if print_result.get("rt_code") not in (0, "0"):
        return fail(f"打印拣货单失败: rt_code={print_result.get('rt_code')}, "
                    f"rt_msg={print_result.get('rt_msg')}", 400, {"logs": logs})

    return ok({
        "orderCode": order_code,
        "pickTaskId": task_id,
        "printPickTask": print_result,
        "message": "打印拣货单成功",
        "logs": logs,
    }, "打印拣货单成功")


# ===================== 打印标签（出库） =====================

def _build_picktask_detail_payload(pick_task_id) -> dict:
    """构造 /pickTaskDetail/pagelist 按拣货任务ID查询明细的入参"""
    return {
        "conditions": [{
            "condition": 1,
            "conditions": [{
                "label": "",
                "selectValue": "",
                "entityObject": {"pickTaskId": pick_task_id},
                "comparisonOperator": "EQ",
                "condition": 1,
            }],
        }],
        "current": 1,
        "size": 30,
        "sorts": [],
    }


@router.post("/print-label")
def wms_print_label(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """打印标签（出库）：
    1. 调用 /pickTask/pagelist 按 pickTicketCode 模糊查询拣货任务
    2. 将返回的 id 作为入参，调用 /pickTaskDetail/pagelist 查询拣货明细
    3. 逐明细调用 /pickTask/printLabel，入参 {"id": 明细id, "qty": 数量, "printQty": 1}
       多明细分别调用，全部成功后返回打印标签成功
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []

    # Step 1: 查询拣货任务
    task_id, err = _fetch_pick_task(base_url, token, order_code, logs)
    if err:
        return err

    # Step 2: 查询拣货明细
    logs.append(f"调用 /pickTaskDetail/pagelist，pickTaskId={task_id}")
    try:
        _, detail_result = _post_json(
            base_url, token, "/pickTaskDetail/pagelist",
            _build_picktask_detail_payload(task_id),
        )
    except WmsHttpError as e:
        return fail(f"查询拣货明细失败: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"查询拣货明细异常: {str(e)}", 500, {"logs": logs})

    if detail_result.get("rt_code") not in (0, "0"):
        return fail(f"/pickTaskDetail/pagelist 返回失败: rt_code={detail_result.get('rt_code')}, "
                    f"rt_msg={detail_result.get('rt_msg')}", 400, {"logs": logs})

    details = _extract_pagelist_records(detail_result)
    if not details:
        return fail(f"拣货任务 {task_id} 无明细数据，无法打印标签", 400, {"logs": logs})
    logs.append(f"拣货任务共 {len(details)} 条明细")

    # Step 3: 逐明细打印标签（数量取分配数量 allocatedQty）
    printed = []
    for idx, d in enumerate(details, start=1):
        detail_id = d.get("id")
        qty = d.get("allocatedQty", d.get("pickedQty", 0))
        try:
            qty = _num(float(qty or 0))
        except (TypeError, ValueError):
            qty = 0

        logs.append(f"[明细{idx}] 调用 /pickTask/printLabel，入参: "
                    f'{{"id": {detail_id}, "qty": {_fmt_qty(qty)}, "printQty": 1}}')
        try:
            _, label_result = _post_json(
                base_url, token, "/pickTask/printLabel",
                {"id": detail_id, "qty": qty, "printQty": 1},
            )
        except WmsHttpError as e:
            return fail(f"[明细{idx}] printLabel HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[明细{idx}] printLabel 异常: {str(e)}", 500, {"logs": logs})

        logs.append(f"[明细{idx}] printLabel 响应: rt_code={label_result.get('rt_code')}, "
                    f"rt_msg={label_result.get('rt_msg')}")
        if label_result.get("rt_code") not in (0, "0"):
            return fail(f"[明细{idx}] 打印标签失败: rt_code={label_result.get('rt_code')}, "
                        f"rt_msg={label_result.get('rt_msg')}", 400, {"logs": logs})
        printed.append({"detailId": detail_id, "qty": qty})

    return ok({
        "orderCode": order_code,
        "pickTaskId": task_id,
        "printedCount": len(printed),
        "printed": printed,
        "message": "打印标签成功",
        "logs": logs,
    }, "打印标签成功")


# ===================== RF拣货（出库） =====================

def _query_pick_task_code(config_id: int, order_code: str, db: Session):
    """SQL查询拣货任务编码：
    select b.code from wms_pick_ticket a
      join wms_pick_task b on a.id = b.pick_ticket_id
      where a.code = :order_code
    返回 (pick_task_code, 错误信息或None)
    """
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT b.code FROM "public"."wms_pick_ticket" a '
            'JOIN "public"."wms_pick_task" b ON a.id = b.pick_ticket_id '
            'WHERE a.code = %s ORDER BY b.id',
            (order_code,),
        )
        rows = [r[0] for r in cur.fetchall()]
        cur.close()
        conn.close()
        if not rows:
            return None, f"未找到发货通知单 '{order_code}' 对应的拣货任务"
        return rows[0], None
    except Exception as e:
        return None, f"SQL查询拣货任务编码失败：{e}"


def _search_pick_by_order_detail(base_url: str, token: str, pick_task_code: str,
                                 location_code: str) -> list:
    """调用 /pickTask/searchPickByOrderDetail，返回明细记录列表"""
    _, result = _post_json(
        base_url, token, "/pickTask/searchPickByOrderDetail",
        {"pickTaskCode": pick_task_code, "locationCode": location_code,
         "current": 1, "size": 5},
    )
    if result.get("rt_code") not in (0, "0"):
        raise RuntimeError(
            f"/pickTask/searchPickByOrderDetail 返回失败: "
            f"rt_code={result.get('rt_code')}, rt_msg={result.get('rt_msg')}")
    return _extract_pagelist_records(result)


@router.post("/rf-pick")
def wms_rf_pick(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """RF拣货（出库）：
    1. SQL查询拣货任务编码 b.code（wms_pick_ticket join wms_pick_task）
    2. 调用 /pickTask/searchPickByOrderDetail（locationCode 为空）取 pickingLocationCode
    3. 携带 pickingLocationCode 再调 /pickTask/searchPickByOrderDetail 取待拣明细
    4. 逐明细调用 /pickTask/pickByItemConfirmPick 确认拣货
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []

    # 前置校验：发货单作业状态
    status, s_err = _query_pick_ticket_status(config_id, order_code, db)
    if s_err:
        logs.append(f"[校验] {s_err}")
        return fail(f"[校验] {s_err}", 400, {"logs": logs})
    logs.append(f"[校验] 发货单状态: job_status={status['job_status']}")
    if str(status["job_status"]) == "2":
        logs.append("[校验] 发货单作业完成，无需拣货")
        return ok({"skipped": True, "logs": logs}, "发货单作业完成，无需拣货")

    # Step 1: SQL 查询拣货任务编码
    logs.append(f"[Step1] SQL查询拣货任务编码: a.code='{order_code}'")
    pick_task_code, err = _query_pick_task_code(config_id, order_code, db)
    if err:
        logs.append(f"[Step1] {err}")
        return fail(f"[Step1] {err}", 400, {"logs": logs})
    logs.append(f"[Step1] 查询成功: pickTaskCode={pick_task_code}")

    # Step 2: searchPickByOrderDetail（locationCode 为空），取 pickingLocationCode
    logs.append(f"[Step2] 调用 /pickTask/searchPickByOrderDetail，"
                f'入参: {{"pickTaskCode": "{pick_task_code}", "locationCode": "", "current": 1, "size": 5}}')
    try:
        first_records = _search_pick_by_order_detail(base_url, token, pick_task_code, "")
    except WmsHttpError as e:
        return fail(f"[Step2] 查询待拣货明细失败: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] 查询待拣货明细异常: {str(e)}", 500, {"logs": logs})
    if not first_records:
        return fail("[Step2] 未查询到待拣货明细（该单可能已全部拣货完成）", 400, {"logs": logs})

    picking_location = first_records[0].get("pickingLocationCode") or ""
    if not picking_location:
        return fail("[Step2] 查询结果缺少 pickingLocationCode", 400, {"logs": logs})
    logs.append(f"[Step2] 查询成功，共 {len(first_records)} 条，pickingLocationCode={picking_location}")

    # Step 3: 携带 pickingLocationCode 再查，取待拣明细
    logs.append(f"[Step3] 调用 /pickTask/searchPickByOrderDetail，"
                f'入参: {{"pickTaskCode": "{pick_task_code}", "locationCode": "{picking_location}", "current": 1, "size": 5}}')
    try:
        records = _search_pick_by_order_detail(base_url, token, pick_task_code, picking_location)
    except WmsHttpError as e:
        return fail(f"[Step3] 查询待拣货明细失败: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step3] 查询待拣货明细异常: {str(e)}", 500, {"logs": logs})
    if not records:
        return fail("[Step3] 携带库位查询无待拣货明细", 400, {"logs": logs})
    logs.append(f"[Step3] 查询成功，待拣货明细 {len(records)} 条")

    # Step 4: 逐明细调用 pickByItemConfirmPick
    confirmed = []
    for idx, r in enumerate(records, start=1):
        tag_code = r.get("tagCode") or ""
        detail_id = r.get("pickTaskDetailId") or r.get("id")
        allocated_qty = r.get("allocatedQty")
        try:
            picked_qty = _num(float(allocated_qty or 0))
        except (TypeError, ValueError):
            picked_qty = 0
        loc = r.get("pickingLocationCode") or picking_location

        confirm_payload = {
            "tagCode": tag_code,
            "pickTaskDetailId": detail_id,
            "pickedQty": picked_qty,
            "pickingLocation": loc,
            "sourcePage": 1,
            "beActualSortPick": False,
        }
        logs.append(f"[Step4][明细{idx}] 调用 /pickTask/pickByItemConfirmPick，入参: "
                    f'{json.dumps(confirm_payload, ensure_ascii=False)}')
        try:
            _, confirm_result = _post_json(
                base_url, token, "/pickTask/pickByItemConfirmPick", confirm_payload)
        except WmsHttpError as e:
            return fail(f"[Step4][明细{idx}] RF拣货确认 HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step4][明细{idx}] RF拣货确认异常: {str(e)}", 500, {"logs": logs})

        logs.append(f"[Step4][明细{idx}] pickByItemConfirmPick 响应: "
                    f"rt_code={confirm_result.get('rt_code')}, rt_msg={confirm_result.get('rt_msg')}")
        if confirm_result.get("rt_code") not in (0, "0"):
            return fail(f"[Step4][明细{idx}] RF拣货失败: rt_code={confirm_result.get('rt_code')}, "
                        f"rt_msg={confirm_result.get('rt_msg')}", 400, {"logs": logs})
        confirmed.append({"pickTaskDetailId": detail_id, "pickedQty": picked_qty})

    return ok({
        "orderCode": order_code,
        "pickTaskCode": pick_task_code,
        "pickingLocationCode": picking_location,
        "confirmedCount": len(confirmed),
        "confirmed": confirmed,
        "message": "RF拣货成功",
        "logs": logs,
    }, "RF拣货成功")


# ===================== 出库质检 =====================

def _fetch_qc_box_items(base_url: str, token: str, box_code: str, logs: list):
    """调用 /out/qc/getBoxItemList，入参 boxOn=box_code（走 query params），返回 data 原始数据"""
    logs.append(f"调用 /out/qc/getBoxItemList，入参: params(boxOn={box_code})")
    _, result = _post_params(base_url, token, "/out/qc/getBoxItemList", {"boxOn": box_code})
    if result.get("rt_code") not in (0, "0"):
        raise RuntimeError(
            f"/out/qc/getBoxItemList 返回失败: rt_code={result.get('rt_code')}, "
            f"rt_msg={result.get('rt_msg')}")
    data = result.get("data")
    if isinstance(data, dict):
        details = data.get("outQcDetails") or []
        logs.append(f"getBoxItemList 成功，明细数={len(details)}")
    else:
        logs.append(f"getBoxItemList 成功，data={data}")
    return data


@router.post("/qc-check")
def wms_qc_check(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """出库质检（RF拣货完成后）：
    1. SQL 查询拣货任务编码 b.code（wms_pick_ticket join wms_pick_task）
    2. 调用 /out/qc/getBoxItemList，入参 boxOn=b.code，取 waitPackageId 明细
    3. 调用 /out/qc/submitForQc，入参 boxNo=b.code、pickTicketCode=输入单号、outQcDetails=明细
    入参：{"orderCode": "发货通知单号"}
    """
    order_code = (payload or {}).get("orderCode", "").strip()
    if not order_code:
        return fail("orderCode 不能为空", 400)

    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url") or ""
    token = get_decrypted_value(db, config_id, "wms_token") or ""
    if not base_url:
        return fail("环境变量缺少 wms_dgxc_url", 400)
    if not token:
        return fail("环境变量缺少 wms_token，请先获取Token", 400)

    logs = []

    # 前置校验：发货单质检状态
    status, s_err = _query_pick_ticket_status(config_id, order_code, db)
    if s_err:
        logs.append(f"[校验] {s_err}")
        return fail(f"[校验] {s_err}", 400, {"logs": logs})
    logs.append(f"[校验] 发货单状态: quality_status={status['quality_status']}")
    if str(status["quality_status"]) == "2":
        logs.append("[校验] 发货单质检完成，无需质检")
        return ok({"skipped": True, "logs": logs}, "发货单质检完成，无需质检")

    # Step 1: SQL 查询拣货任务编码
    logs.append(f"[Step1] SQL查询拣货任务编码: a.code='{order_code}'")
    pick_task_code, err = _query_pick_task_code(config_id, order_code, db)
    if err:
        logs.append(f"[Step1] {err}")
        return fail(f"[Step1] {err}", 400, {"logs": logs})
    logs.append(f"[Step1] 查询成功: boxNo={pick_task_code}")

    # Step 2: getBoxItemList
    logs.append(f"[Step2] 调用 /out/qc/getBoxItemList")
    try:
        qc_data = _fetch_qc_box_items(base_url, token, pick_task_code, logs)
    except RuntimeError as e:
        return fail(f"[Step2] {e}", 400, {"logs": logs})
    except WmsHttpError as e:
        return fail(f"[Step2] getBoxItemList HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] getBoxItemList 异常: {str(e)}", 500, {"logs": logs})
    if not qc_data:
        return fail(f"[Step2] getBoxItemList 无明细数据（该拣货任务可能未完成RF拣货或无需质检）", 400, {"logs": logs})

    # Step 3: submitForQc（在 getBoxItemList 返回的 data 基础上，给每条明细补 quantityProblem/badCause）
    if isinstance(qc_data, dict):
        for d in qc_data.get("outQcDetails", []):
            d["quantityProblem"] = "数量正常"
            d["badCause"] = "-"
    logs.append(f"[Step3] 调用 /out/qc/submitForQc，入参: "
                f"{json.dumps(qc_data, ensure_ascii=False)[:400]}...")
    try:
        _, submit_result = _post_json(base_url, token, "/out/qc/submitForQc", qc_data)
    except WmsHttpError as e:
        return fail(f"[Step3] submitForQc HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step3] submitForQc 异常: {str(e)}", 500, {"logs": logs})

    logs.append(f"[Step3] submitForQc 响应: rt_code={submit_result.get('rt_code')}, "
                f"rt_msg={submit_result.get('rt_msg')}")
    if submit_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step3] 质检失败: rt_code={submit_result.get('rt_code')}, "
                    f"rt_msg={submit_result.get('rt_msg')}", 400, {"logs": logs})

    detail_count = len(qc_data.get("outQcDetails", [])) if isinstance(qc_data, dict) else 0
    return ok({
        "orderCode": order_code,
        "boxNo": pick_task_code,
        "qcDetailCount": detail_count,
        "submitForQc": submit_result,
        "message": "质检成功",
        "logs": logs,
    }, "质检成功")


def _query_pick_ticket_id(config_id: int, order_code: str, db: Session):
    """SQL查询发货通知单ID：select id from wms_pick_ticket where code = :order_code"""
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT id FROM "public"."wms_pick_ticket" WHERE code = %s',
            (order_code,),
        )
        rows = [r[0] for r in cur.fetchall()]
        cur.close()
        conn.close()
        if not rows:
            return None, f"未找到发货通知单 '{order_code}'"
        return rows[0], None
    except Exception as e:
        return None, f"SQL查询失败: {e}"


def _query_pick_ticket_status(config_id: int, order_code: str, db: Session):
    """SQL查询发货单状态：
    select job_status, quality_status, binning_status, code_disk_status, associate_status
    from wms_pick_ticket where code = :order_code
    返回 (status_dict, 错误信息或None)
    """
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT job_status, quality_status, binning_status, code_disk_status, associate_status '
            'FROM "public"."wms_pick_ticket" WHERE code = %s',
            (order_code,),
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            return None, f"未找到发货通知单 '{order_code}'"
        return {
            "job_status": row[0],
            "quality_status": row[1],
            "binning_status": row[2],
            "code_disk_status": row[3],
            "associate_status": row[4],
        }, None
    except Exception as e:
        return None, f"SQL查询发货单状态失败: {e}"


def _query_disk_code(config_id: int, order_code: str, db: Session):
    """SQL查询码盘编码（wms_delivery_handover.code）：
    select code from wms_delivery_handover where pick_ticket_code = :order_code order by id desc limit 1
    返回 (disk_code, 错误信息或None)
    """
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT code FROM "public"."wms_delivery_handover" '
            'WHERE pick_ticket_code = %s ORDER BY id DESC LIMIT 1',
            (order_code,),
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            return None, f"未找到发货通知单 '{order_code}' 对应的码盘记录"
        return row[0], None
    except Exception as e:
        return None, f"SQL查询码盘编码失败: {e}"


@router.post("/allocate-carrier")
def allocate_carrier(config_id: int, body: dict, db: Session = Depends(get_db)):
    """分配承运商：SQL查id → /pickTicket/allocateCarrierByHand"""
    order_code = (body.get("orderCode") or "").strip()
    if not order_code:
        return fail("请输入发货通知单号", 400)

    logs = []
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url")
    if not base_url:
        return fail("环境变量 wms_dgxc_url 未配置", 400)
    base_url = base_url.rstrip("/")
    token = get_decrypted_value(db, config_id, "wms_token")
    if not token:
        return fail("环境变量 wms_token 未配置，请先获取Token", 400)

    # Step1: SQL查询id
    ticket_id, err = _query_pick_ticket_id(config_id, order_code, db)
    if err:
        logs.append(f"[Step1] SQL查询失败: {err}")
        return fail(err, 400, {"logs": logs})
    logs.append(f"[Step1] SQL查询成功: id={ticket_id}")

    # Step2: allocateCarrierByHand
    payload = {
        "carrierId": 77,
        "carrierServiceId": 202,
        "ids": [ticket_id],
    }
    logs.append(f"[Step2] 调用 /pickTicket/allocateCarrierByHand，入参: {json.dumps(payload, ensure_ascii=False)}")
    try:
        _, result = _post_json(base_url, token, "/pickTicket/allocateCarrierByHand", payload)
    except WmsHttpError as e:
        return fail(f"[Step2] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] 异常: {e}", 500, {"logs": logs})

    logs.append(f"[Step2] 响应: rt_code={result.get('rt_code')}, rt_msg={result.get('rt_msg')}")
    if result.get("rt_code") not in (0, "0"):
        return fail(f"分配承运商失败: rt_code={result.get('rt_code')}, rt_msg={result.get('rt_msg')}", 400, {"logs": logs})

    return ok({
        "orderCode": order_code,
        "ticketId": ticket_id,
        "message": "分配承运商成功",
        "logs": logs,
    }, "分配承运商成功")


def _query_recheck_details(config_id: int, order_code: str, db: Session):
    """SQL查询复核包装明细：
    select b.code, c.id, d.code, c.picked_qty
    from wms_pick_ticket a
    join wms_pick_task b on a.id = b.pick_ticket_id
    join wms_pick_task_detail c on b.id = c.pick_task_id
    join wms_item d on c.item_id = d.id
    where a.code = :order_code
    返回 [(box_no, detail_id, item_code, picked_qty), ...]
    """
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute(
            'SELECT b.code, c.id, d.code, c.picked_qty '
            'FROM "public"."wms_pick_ticket" a '
            'JOIN "public"."wms_pick_task" b ON a.id = b.pick_ticket_id '
            'JOIN "public"."wms_pick_task_detail" c ON b.id = c.pick_task_id '
            'JOIN "public"."wms_item" d ON c.item_id = d.id '
            'WHERE a.code = %s ORDER BY c.id',
            (order_code,),
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        if not rows:
            return None, f"未找到发货通知单 '{order_code}' 的拣货明细"
        return rows, None
    except Exception as e:
        return None, f"SQL查询失败: {e}"


def _query_item_id(config_id: int, item_code: str, db: Session):
    """SQL查询物料ID：select id from wms_item where code = :item_code"""
    cfg = db.query(EnvConfig).filter(EnvConfig.id == config_id).first()
    if not cfg:
        return None, "环境配置不存在"
    if cfg.db_type != "postgresql":
        return None, f"暂不支持的数据库类型：{cfg.db_type}"
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=cfg.db_host, port=cfg.db_port,
            user=cfg.db_user, password=cfg.db_password,
            dbname=cfg.db_name, connect_timeout=8,
        )
        cur = conn.cursor()
        cur.execute('SELECT id FROM "public"."wms_item" WHERE code = %s', (item_code,))
        rows = [r[0] for r in cur.fetchall()]
        cur.close()
        conn.close()
        if not rows:
            return None, f"未找到物料编码 '{item_code}'"
        return rows[0], None
    except Exception as e:
        return None, f"SQL查询失败: {e}"


@router.post("/recheck-packaging")
def recheck_packaging(config_id: int, body: dict, db: Session = Depends(get_db)):
    """复核包装：SQL查b.code → boxNoScanning(取waitPackageList) → 逐条 materialLabelScanning → submit（重量为0则维护物料重量）→ 全部submit完成后统一 completed"""
    order_code = (body.get("orderCode") or "").strip()
    if not order_code:
        return fail("请输入发货通知单号", 400)

    logs = []
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url")
    if not base_url:
        return fail("环境变量 wms_dgxc_url 未配置", 400)
    base_url = base_url.rstrip("/")
    token = get_decrypted_value(db, config_id, "wms_token")
    if not token:
        return fail("环境变量 wms_token 未配置，请先获取Token", 400)

    # 前置校验：发货单装箱状态
    status, s_err = _query_pick_ticket_status(config_id, order_code, db)
    if s_err:
        logs.append(f"[校验] {s_err}")
        return fail(f"[校验] {s_err}", 400, {"logs": logs})
    logs.append(f"[校验] 发货单状态: binning_status={status['binning_status']}")
    if str(status["binning_status"]) == "2":
        logs.append("[校验] 发货单装箱完成，无需装箱")
        return ok({"skipped": True, "logs": logs}, "发货单装箱完成，无需装箱")

    # Step1: SQL查询拣货任务编码(b.code)
    box_no, err = _query_pick_task_code(config_id, order_code, db)
    if err:
        logs.append(f"[Step1] SQL查询失败: {err}")
        return fail(err, 400, {"logs": logs})
    logs.append(f"[Step1] SQL查询成功: boxNo={box_no}")

    # Step2: boxNoScanning
    scan_payload = {"boxNo": box_no}
    logs.append(f"[Step2] 调用 /recheckPackaging/boxNoScanning，入参: {json.dumps(scan_payload, ensure_ascii=False)}")
    try:
        _, scan_result = _post_json(base_url, token, "/recheckPackaging/boxNoScanning", scan_payload)
    except WmsHttpError as e:
        return fail(f"[Step2] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] 异常: {e}", 500, {"logs": logs})
    logs.append(f"[Step2] 响应: rt_code={scan_result.get('rt_code')}, rt_msg={scan_result.get('rt_msg')}")
    if scan_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step2] boxNoScanning失败: rt_code={scan_result.get('rt_code')}, rt_msg={scan_result.get('rt_msg')}", 400, {"logs": logs})

    # 从返回数据中取 workbenchId 和 waitPackageList
    scan_data = scan_result.get("data") or {}
    workbench_id = scan_data.get("workbenchId") or scan_data.get("workbench_id") or 667
    wait_package_list = scan_data.get("waitPackageList") or []
    logs.append(f"[Step2] workbenchId={workbench_id}, waitPackageList明细数={len(wait_package_list)}")

    if not wait_package_list:
        logs.append("[Step2] waitPackageList为空，无需复核包装")
        return ok({"orderCode": order_code, "boxNo": box_no, "detailCount": 0,
                    "packageNos": [], "message": "复核包装成功（无待包装明细）", "logs": logs},
                   "复核包装成功（无待包装明细）")

    # 构建materialLabel列表：id^itemCode^unPackQty^0（跳过unPackQty<=0的明细）
    material_labels = []
    for wp in wait_package_list:
        unpack_qty = wp.get("unPackQty") or 0
        if unpack_qty <= 0:
            logs.append(f"  跳过 unPackQty<=0 的明细: id={wp.get('id')}, itemCode={wp.get('itemCode')}, unPackQty={unpack_qty}")
            continue
        ml = f"{wp.get('id')}^{wp.get('itemCode')}^{unpack_qty}^0"
        material_labels.append((ml, wp.get("itemCode")))
        logs.append(f"  拼接 materialLabel: {ml} (id={wp.get('id')}, itemCode={wp.get('itemCode')}, unPackQty={unpack_qty})")

    package_nos = []
    # 第一阶段：逐条调用 materialLabelScanning → submit，收集 packageNo/weight/itemCode
    packaged_items = []
    for idx, (material_label, item_code) in enumerate(material_labels):
        logs.append(f"\n--- 明细 {idx + 1}/{len(material_labels)}: materialLabel={material_label} ---")

        # Step3: materialLabelScanning
        ml_payload = {"materialLabel": material_label, "boxNo": box_no}
        logs.append(f"[Step3] 调用 /recheckPackaging/materialLabelScanning，入参: {json.dumps(ml_payload, ensure_ascii=False)}")
        try:
            _, ml_result = _post_json(base_url, token, "/recheckPackaging/materialLabelScanning", ml_payload)
        except WmsHttpError as e:
            return fail(f"[Step3] HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step3] 异常: {e}", 500, {"logs": logs})
        logs.append(f"[Step3] 响应: rt_code={ml_result.get('rt_code')}, rt_msg={ml_result.get('rt_msg')}")
        if ml_result.get("rt_code") not in (0, "0"):
            return fail(f"[Step3] materialLabelScanning失败: rt_code={ml_result.get('rt_code')}, rt_msg={ml_result.get('rt_msg')}", 400, {"logs": logs})

        ml_data = ml_result.get("data") or {}
        pick_qty = ml_data.get("qty") or ml_data.get("pickQty") or ml_data.get("pick_qty") or 0
        logs.append(f"[Step3] qty(pickQty)={pick_qty}")

        # Step4: submit
        submit_payload = {
            "boxNo": box_no,
            "workbenchId": workbench_id,
            "qty": pick_qty,
            "materialLabel": material_label,
        }
        logs.append(f"[Step4] 调用 /recheckPackaging/submit，入参: {json.dumps(submit_payload, ensure_ascii=False)}")
        try:
            _, submit_result = _post_json(base_url, token, "/recheckPackaging/submit", submit_payload)
        except WmsHttpError as e:
            return fail(f"[Step4] HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step4] 异常: {e}", 500, {"logs": logs})
        logs.append(f"[Step4] 响应: rt_code={submit_result.get('rt_code')}, rt_msg={submit_result.get('rt_msg')}")
        if submit_result.get("rt_code") not in (0, "0"):
            return fail(f"[Step4] submit失败: rt_code={submit_result.get('rt_code')}, rt_msg={submit_result.get('rt_msg')}", 400, {"logs": logs})

        submit_data = submit_result.get("data") or {}
        package_no = submit_data.get("packageNo") or submit_data.get("package_no") or ""
        theoretical_weight = submit_data.get("theoreticalWeight")
        if theoretical_weight is None:
            theoretical_weight = submit_data.get("theoretical_weight")
        if theoretical_weight is None:
            theoretical_weight = 1
        logs.append(f"[Step4] packageNo={package_no}, theoreticalWeight={theoretical_weight}")

        # 若theoreticalWeight为0，维护物料重量
        if theoretical_weight == 0 or theoretical_weight == 0.0:
            logs.append(f"[Step4.5] theoreticalWeight=0，根据物料编码 {item_code} 查询物料ID…")
            item_id, item_err = _query_item_id(config_id, item_code, db)
            if item_err:
                logs.append(f"[Step4.5] SQL查询物料ID失败: {item_err}")
            else:
                logs.append(f"[Step4.5] SQL查询成功: item_id={item_id}")
                weight_payload = {"ids": [str(item_id)], "weight": 1}
                logs.append(f"[Step4.5] 调用 /item/updateWeights，入参: {json.dumps(weight_payload, ensure_ascii=False)}")
                try:
                    _, weight_result = _post_json(base_url, token, "/item/updateWeights", weight_payload)
                except WmsHttpError as e:
                    return fail(f"[Step4.5] HTTP错误: {e}", 400, {"logs": logs})
                except Exception as e:
                    return fail(f"[Step4.5] 异常: {e}", 500, {"logs": logs})
                logs.append(f"[Step4.5] 响应: rt_code={weight_result.get('rt_code')}, rt_msg={weight_result.get('rt_msg')}")
                if weight_result.get("rt_code") not in (0, "0"):
                    return fail(f"[Step4.5] updateWeights失败: rt_code={weight_result.get('rt_code')}, rt_msg={weight_result.get('rt_msg')}", 400, {"logs": logs})
                theoretical_weight = 1
                logs.append(f"[Step4.5] 物料重量已维护为1，theoreticalWeight 更新为 {theoretical_weight}")

        # 保存packageNo到环境变量
        if package_no:
            upsert_variable(db, config_id, "wms_package_no", package_no, description="复核包装包裹号")
            logs.append(f"已写入环境变量 wms_package_no = {package_no}")
            package_nos.append(package_no)

        packaged_items.append({
            "packageNo": package_no,
            "theoreticalWeight": theoretical_weight,
            "itemCode": item_code,
        })

    # 第二阶段：所有 submit 完成后，统一调用 completed
    logs.append(f"\n所有 submit 已完成（共 {len(packaged_items)} 条），开始调用 /recheckPackaging/completed …")
    for idx, item in enumerate(packaged_items):
        completed_payload = {
            "boxNo": box_no,
            "packageNo": item["packageNo"],
            "packageType": f"#{item['itemCode']}",
            "qty": 1,
            "weight": item["theoreticalWeight"],
            "workbenchId": workbench_id,
            "checkWeight": True,
        }
        logs.append(f"[Step5] ({idx + 1}/{len(packaged_items)}) 调用 /recheckPackaging/completed，入参: {json.dumps(completed_payload, ensure_ascii=False)}")
        try:
            _, completed_result = _post_json(base_url, token, "/recheckPackaging/completed", completed_payload)
        except WmsHttpError as e:
            return fail(f"[Step5] HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step5] 异常: {e}", 500, {"logs": logs})
        logs.append(f"[Step5] 响应: rt_code={completed_result.get('rt_code')}, rt_msg={completed_result.get('rt_msg')}")
        if completed_result.get("rt_code") not in (0, "0"):
            return fail(f"[Step5] completed失败: rt_code={completed_result.get('rt_code')}, rt_msg={completed_result.get('rt_msg')}", 400, {"logs": logs})
        logs.append(f"[Step5] 包裹 {idx + 1} 复核包装完成")

    return ok({
        "orderCode": order_code,
        "boxNo": box_no,
        "detailCount": len(material_labels),
        "packageNos": package_nos,
        "message": "复核包装成功",
        "logs": logs,
    }, "复核包装成功")


@router.post("/delivery-handover")
def delivery_handover(config_id: int, body: dict, db: Session = Depends(get_db)):
    """发运交接：
    前置校验：code_disk_status=2且associate_status=2 → 已完成；code_disk_status=2且associate_status≠2 → 跳过码盘仅handoverFinish；code_disk_status≠2 → 全流程(record→confirm→finish→handoverFinish)
    """
    pallet_no = (body.get("palletNo") or "").strip()
    order_code = (body.get("orderCode") or "").strip()
    if not order_code:
        return fail("发货通知单号不能为空", 400)
    if not pallet_no:
        return fail("码盘号不能为空", 400)

    logs = []
    base_url = get_decrypted_value(db, config_id, "wms_dgxc_url")
    if not base_url:
        return fail("环境变量 wms_dgxc_url 未配置", 400)
    base_url = base_url.rstrip("/")
    token = get_decrypted_value(db, config_id, "wms_token")
    if not token:
        return fail("环境变量 wms_token 未配置，请先获取Token", 400)

    # 前置校验：发货单码盘/交接状态
    status, s_err = _query_pick_ticket_status(config_id, order_code, db)
    if s_err:
        logs.append(f"[校验] {s_err}")
        return fail(f"[校验] {s_err}", 400, {"logs": logs})
    cd_status = str(status["code_disk_status"])
    as_status = str(status["associate_status"])
    logs.append(f"[校验] 发货单状态: code_disk_status={cd_status}, associate_status={as_status}")

    # Case1: 码盘完成且交接完成 → 无需操作
    if cd_status == "2" and as_status == "2":
        logs.append("[校验] 发货单码盘完成、交接完成，无需码盘、交接")
        return ok({"skipped": True, "logs": logs}, "发货单码盘完成、交接完成，无需码盘、交接")

    # Case2: 码盘完成但交接未完成 → 跳过码盘接口，仅调用 handoverFinish
    if cd_status == "2" and as_status != "2":
        logs.append("[校验] 码盘已完成，跳过码盘接口，仅调用交接完成")
        disk_code, d_err = _query_disk_code(config_id, order_code, db)
        if d_err:
            logs.append(f"[校验] {d_err}")
            return fail(f"[校验] {d_err}", 400, {"logs": logs})
        logs.append(f"[校验] 查询码盘编码: {disk_code}")
        logs.append(f"[Step4] POST /deliveryHandover/handoverFinish?code={disk_code}")
        try:
            _, handover_result = _post_params(base_url, token, "/deliveryHandover/handoverFinish", {"code": disk_code})
        except WmsHttpError as e:
            return fail(f"[Step4] HTTP错误: {e}", 400, {"logs": logs})
        except Exception as e:
            return fail(f"[Step4] 异常: {e}", 500, {"logs": logs})
        logs.append(f"[Step4] 响应: rt_code={handover_result.get('rt_code')}, rt_msg={handover_result.get('rt_msg')}")
        if handover_result.get("rt_code") not in (0, "0"):
            return fail(f"[Step4] handoverFinish失败: rt_code={handover_result.get('rt_code')}, rt_msg={handover_result.get('rt_msg')}", 400, {"logs": logs})
        return ok({"skipped": True, "code": disk_code, "logs": logs}, "交接完成（跳过码盘）")

    # Case3: 码盘未完成 → 全流程 record → confirm → finish → handoverFinish
    # 读取环境变量 wms_package_no
    package_no = get_decrypted_value(db, config_id, "wms_package_no")
    logs.append(f"环境变量 wms_package_no = {package_no or '(空)'}")

    # Step1: record
    logs.append(f"[Step1] POST /deliveryHandover/record?palletNo={pallet_no}")
    try:
        _, record_result = _post_params(base_url, token, "/deliveryHandover/record", {"palletNo": pallet_no})
    except WmsHttpError as e:
        return fail(f"[Step1] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step1] 异常: {e}", 500, {"logs": logs})
    logs.append(f"[Step1] 响应: rt_code={record_result.get('rt_code')}, rt_msg={record_result.get('rt_msg')}")
    if record_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step1] record失败: rt_code={record_result.get('rt_code')}, rt_msg={record_result.get('rt_msg')}", 400, {"logs": logs})

    record_data = record_result.get("data") or {}
    disk_code = record_data.get("code") or ""
    returned_pallet = record_data.get("palletNo") or pallet_no
    logs.append(f"[Step1] code={disk_code}, palletNo={returned_pallet}")

    # Step2: confirm
    confirm_payload = {
        "code": disk_code,
        "packageNo": package_no or "",
        "palletNo": returned_pallet,
    }
    logs.append(f"[Step2] POST /deliveryHandover/confirm，入参: {json.dumps(confirm_payload, ensure_ascii=False)}")
    try:
        _, confirm_result = _post_json(base_url, token, "/deliveryHandover/confirm", confirm_payload)
    except WmsHttpError as e:
        return fail(f"[Step2] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step2] 异常: {e}", 500, {"logs": logs})
    logs.append(f"[Step2] 响应: rt_code={confirm_result.get('rt_code')}, rt_msg={confirm_result.get('rt_msg')}")
    if confirm_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step2] confirm失败: rt_code={confirm_result.get('rt_code')}, rt_msg={confirm_result.get('rt_msg')}", 400, {"logs": logs})

    # Step3: finish
    logs.append(f"[Step3] POST /deliveryHandover/finish?palletNo={returned_pallet}")
    try:
        _, finish_result = _post_params(base_url, token, "/deliveryHandover/finish", {"palletNo": returned_pallet})
    except WmsHttpError as e:
        return fail(f"[Step3] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step3] 异常: {e}", 500, {"logs": logs})
    logs.append(f"[Step3] 响应: rt_code={finish_result.get('rt_code')}, rt_msg={finish_result.get('rt_msg')}")
    if finish_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step3] finish失败: rt_code={finish_result.get('rt_code')}, rt_msg={finish_result.get('rt_msg')}", 400, {"logs": logs})

    # Step4: handoverFinish
    logs.append(f"[Step4] POST /deliveryHandover/handoverFinish?code={disk_code}")
    try:
        _, handover_result = _post_params(base_url, token, "/deliveryHandover/handoverFinish", {"code": disk_code})
    except WmsHttpError as e:
        return fail(f"[Step4] HTTP错误: {e}", 400, {"logs": logs})
    except Exception as e:
        return fail(f"[Step4] 异常: {e}", 500, {"logs": logs})
    logs.append(f"[Step4] 响应: rt_code={handover_result.get('rt_code')}, rt_msg={handover_result.get('rt_msg')}")
    if handover_result.get("rt_code") not in (0, "0"):
        return fail(f"[Step4] handoverFinish失败: rt_code={handover_result.get('rt_code')}, rt_msg={handover_result.get('rt_msg')}", 400, {"logs": logs})

    return ok({
        "palletNo": returned_pallet,
        "code": disk_code,
        "message": "发运交接成功",
        "logs": logs,
    }, "发运交接成功")

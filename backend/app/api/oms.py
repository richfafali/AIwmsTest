"""OMS 操作 API（获取 Token 等）"""
import json
import re
import time
import uuid
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..deps import get_db
from ..crud.env_variable import get_decrypted_value, upsert_variable
from ..models.env_db_config import EnvDbConfig
from ..schemas.common import ok, fail

router = APIRouter()

# 审核发货单：销管数据库配置名称、发货单审核接口固定注释、兜底密码
SALES_DB_CONFIG_NAME = "销管数据库-UAT"
DELIVERY_AGREE_COMMENT = "YF测试审核"
DELIVERY_AGREE_PATH = "/deliveryLocal/crm/delivery/api/online/delivery/agree"


def _normalize_order_no(raw):
    """提取纯单据号，去除上游响应/入参中“订单号：YHDSO-xxx”之类的中文前缀。"""
    text = str(raw or "").strip()
    if not text:
        return ""
    # 优先提取形如 YHDSO-202610130070 的单据号编码
    match = re.search(r"[A-Za-z]{2,}-[0-9]{6,}[0-9A-Za-z-]*", text)
    if match:
        return match.group(0)
    # 兜底：去掉“xxx订单号：/客户订单号：”等标签前缀
    return re.sub(r"^.*?订单号[:：]\s*", "", text).strip()


# ESB 在线令牌按环境从敏感变量注入，源码不提供回退值。


@router.post("/get-token")
def oms_get_token(config_id: int, db: Session = Depends(get_db)):
    """调用 OMS /oauth/token 获取 Token，成功后写入环境变量 oms_token"""
    base_url = get_decrypted_value(db, config_id, "oms_base_url") or ""
    username = get_decrypted_value(db, config_id, "oms_username") or ""
    password = get_decrypted_value(db, config_id, "oms_password") or ""
    client_id = get_decrypted_value(db, config_id, "client_id") or ""
    client_secret = get_decrypted_value(db, config_id, "client_secret") or ""
    company_code = get_decrypted_value(db, config_id, "oms_company_code") or "010000"

    missing = [k for k, v in (
        ("oms_base_url", base_url), ("oms_username", username),
        ("oms_password", password), ("client_id", client_id),
        ("client_secret", client_secret),
    ) if not v]
    if missing:
        return fail(f"环境变量缺少 {' / '.join(missing)}", 400)

    query = urllib.parse.urlencode({
        "grant_type": "password",
        "username": username,
        "password": password,
        "client_id": client_id,
        "client_secret": client_secret,
        "companyCode": company_code,
    })
    url = f"{base_url.rstrip('/')}/oauth/token?{query}"
    req = urllib.request.Request(url, data=b"", method="POST")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            # OMS 双层包装：token 在 data 内；兼容 OAuth2 标准（顶层 access_token/token）
            data = result.get("data") if isinstance(result.get("data"), dict) else {}
            token = (data.get("token") or data.get("access_token")
                     or result.get("access_token") or result.get("token") or "")
            if token:
                upsert_variable(db, config_id, "oms_token", token,
                                description="OMS 接口 Token")
                return ok({
                    "success": True,
                    "token": token,
                    "tokenType": data.get("tokenType") or result.get("token_type", ""),
                    "expiresIn": data.get("expire") or result.get("expires_in", ""),
                    "refreshToken": data.get("refreshToken") or result.get("refresh_token", ""),
                }, "获取Token成功并已写入环境变量")
            # 未取到 token，透传 OMS 返回信息（避免把业务"成功"文案直接弹为错误）
            detail = result.get("error_description") or ""
            if not detail and result.get("code") not in (0, "0", None):
                detail = result.get("message") or ""
            return fail(f"未获取到Token（OMS返回: {detail or body[:100]}）", 400)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        detail = err_body
        try:
            detail = json.loads(err_body).get("error_description", err_body)
        except Exception:
            pass
        return fail(f"OMS返回错误({e.code}): {detail}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接OMS失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"获取Token异常: {str(e)}", 500)


@router.post("/import-sap-inventory")
def oms_import_sap_inventory(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 ESB /ESB_SAP_031 导入 SAP 库存
    前端入参：
    {
      "data": [
        {"material": "100726599", "entryQnt": 2000, "zlgort": "01.01", "plant": "1011"}
      ]
    }
    """
    esb_url = get_decrypted_value(db, config_id, "esb_url") or ""
    if not esb_url:
        return fail("环境变量缺少 esb_url", 400)

    items = payload.get("data", [])
    if not items:
        return fail("导入数据不能为空", 400)

    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    timestamp_suffix = str(int(time.time()))[-8:]
    msgid = f"GYL.OMS_{uuid.uuid4().hex[:24]}{timestamp_suffix}"
    serial = f"{now.hour:02d}{now.minute:02d}"
    pstng_date = f"{date_str}{serial}"
    doc_date = f"{date_str}{serial}"

    item_list = []
    for idx, row in enumerate(items, 1):
        material = str(row.get("material", "")).strip()
        entry_qnt = str(row.get("entryQnt", row.get("qty", 1000))).strip()
        zlgort = str(row.get("zlgort", row.get("erpCode", "01.01"))).strip()
        plant = str(row.get("plant", row.get("locationCode", "1011"))).strip()
        if not material:
            return fail("物料编码不能为空", 400)
        item_list.append({
            "MOVE_TYPE": "561",
            "MVT_IND": "",
            "MATERIAL": material,
            "PLANT": plant,
            "ZLGORT": zlgort,
            "ENTRY_QNT": entry_qnt,
            "PRE_GR_NO": "",
            "NT_DOC_NO": "",
            "ENTRY_UOM": "PCS",
            "GR_RCPT": str(idx),
            "ZRSPOS": str(idx),
        })

    body = {
        "IFID": "ESB_SAP_031",
        "MSGID": msgid,
        "REQUEST": [{
            "header": {
                "GM_CODE": "06",
                "ZSYSTEM": "OMS",
                "PSTNG_DATE": pstng_date,
                "DOC_DATE": doc_date,
                "HEADER_TXT": "TESTSTOCK" + date_str + serial,
            },
            "ITEM": item_list,
        }],
    }

    url = f"{esb_url.rstrip('/')}/ESB_SAP_031"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    online_token = get_decrypted_value(db, config_id, "esb_online_token_031")
    if not online_token:
        return fail("ESB token is not configured", 400)
    req.add_header("OnlineToken", online_token)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_body = resp.read().decode("utf-8")
            result = json.loads(resp_body)
            # ESB 返回 MSGTY="S" 表示成功，"E" 表示失败
            msgty = result.get("MSGTY", "")
            msgtx = result.get("MSGTX", "")
            is_success = msgty == "S"
            return ok({
                "result": result,
                "requestUrl": url,
                "requestBody": body,
            }, f"导入SAP库存成功: {msgtx}" if is_success
               else f"导入SAP库存失败: {msgtx or '未知错误'}")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return fail(f"ESB返回错误({e.code}): {err_body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接ESB失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"导入SAP库存异常: {str(e)}", 500)


@router.post("/query-sap-available")
def oms_query_sap_available(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """调用 ESB /ESB_SAP_046 查询 SAP 可用量
    前端入参：
    {
      "data": [
        {"material": "104356539", "docTyp": "6", "plant": "1011"}
      ]
    }
    注意：ESB_SAP_046 的 REQUEST 字段为 JSON 字符串（非对象）。
    """
    esb_url = get_decrypted_value(db, config_id, "esb_url") or ""
    if not esb_url:
        return fail("环境变量缺少 esb_url", 400)

    items = payload.get("data", [])
    if not items:
        return fail("查询数据不能为空", 400)

    plant = str(items[0].get("plant", "1011")).strip()
    ava_qty_list = []
    for row in items:
        material = str(row.get("material", "")).strip()
        doc_typ = str(row.get("docTyp", row.get("orderType", "6"))).strip()
        if not material:
            return fail("物料编码不能为空", 400)
        ava_qty_list.append({"docTyp": doc_typ, "MATERIAL": material})

    timestamp_suffix = str(int(time.time()))[-8:]
    msgid = f"PD.PC_{uuid.uuid4().hex[:24]}{timestamp_suffix}"

    # REQUEST 必须是 JSON 字符串
    request_str = json.dumps(
        {"PLANT": plant, "avaQtyList": ava_qty_list},
        ensure_ascii=False, separators=(",", ":")
    )

    body = {
        "IFID": "ESB_SAP_046",
        "MSGID": msgid,
        "REQUEST": request_str,
    }

    url = f"{esb_url.rstrip('/')}/ESB_SAP_046"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    online_token = get_decrypted_value(db, config_id, "esb_online_token_046")
    if not online_token:
        return fail("ESB token is not configured", 400)
    req.add_header("OnlineToken", online_token)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_body = resp.read().decode("utf-8")
            result = json.loads(resp_body)
            # ESB 返回 MSGTY/MSGTX/RESPONSE，其中 RESPONSE 为 JSON 字符串
            msgty = result.get("MSGTY", "")
            msgtx = result.get("MSGTX", "")
            is_success = msgty == "S"

            # 解析 RESPONSE，扁平化为前端可直接渲染的行
            rows = []
            resp_data = {}
            try:
                resp_data = json.loads(result.get("RESPONSE", "{}") or "{}")
            except Exception:
                resp_data = {}
            resp_plant = resp_data.get("PLANT", "")
            for item in resp_data.get("AVAQTYLIST", []) or []:
                rows.append({
                    "plant": item.get("PLANT", resp_plant),
                    "docTyp": item.get("DOCTYP", ""),
                    "material": item.get("MATERIAL", ""),
                    "avaQty": item.get("AVAQTY", 0),
                    "zlpsl": item.get("ZLPSL", 0),
                    "lgort": item.get("LGORT", ""),
                })

            return ok({
                "success": is_success,
                "rows": rows,
                "result": result,
                "requestUrl": url,
                "requestBody": body,
            }, f"查询SAP可用量成功: {msgtx}，共 {len(rows)} 条" if is_success
               else f"查询SAP可用量失败: {msgtx or '未知错误'}")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return fail(f"ESB返回错误({e.code}): {err_body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接ESB失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"查询SAP可用量异常: {str(e)}", 500)


def _sales_call_api(sales_url, path, body, token, resource_code="yhd-crm-customerQuote"):
    """调用 sales_url 下的接口，返回解析后的 JSON"""
    url = f"{sales_url.rstrip('/')}/{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    req.add_header("X-Resource-Code", resource_code)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _request_sales_token(sales_url, app_id, username, password):
    """调用销管 /yhd-service-crm/getNewToken 换取 Token，返回 (token, err)"""
    body = json.dumps({
        "grantType": "password",
        "appId": app_id,
        "username": username,
        "password": password,
    }, ensure_ascii=False).encode("utf-8")
    url = f"{sales_url.rstrip('/')}/sale/api/yhd-service-crm/getNewToken"
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_body = resp.read().decode("utf-8")
            result = json.loads(resp_body)
            data = result.get("data")
            if isinstance(data, dict):
                token = data.get("token") or data.get("access_token") or ""
            else:
                token = str(data or "") if data else ""
            if token:
                return token, None
            detail = result.get("rt_msg") or result.get("message") or resp_body[:100]
            return None, f"获取sales_token失败（{detail}）"
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return None, f"获取sales_token失败({e.code}): {err_body[:200]}"
    except Exception as e:
        return None, f"获取sales_token异常: {str(e)}"


def _get_sales_token(db, config_id):
    """调用 sales_url /yhd-service-crm/getNewToken 获取 sales_token，写入环境变量并返回"""
    sales_url = get_decrypted_value(db, config_id, "sales_url") or ""
    app_id = get_decrypted_value(db, config_id, "sales_appId") or ""
    username = get_decrypted_value(db, config_id, "sales_username") or ""
    password = get_decrypted_value(db, config_id, "sales_password") or ""

    missing = [k for k, v in (
        ("sales_url", sales_url), ("sales_appId", app_id),
        ("sales_username", username), ("sales_password", password),
    ) if not v]
    if missing:
        return None, f"环境变量缺少 {' / '.join(missing)}"

    token, err = _request_sales_token(sales_url, app_id, username, password)
    if token:
        upsert_variable(db, config_id, "sales_token", token,
                        description="Sales 接口 Token")
    return token, err


@router.post("/get-sales-token")
def oms_get_sales_token(config_id: int, db: Session = Depends(get_db)):
    """调用 sales_url /yhd-service-crm/getNewToken 获取销管 Token，写入环境变量 sales_token"""
    token, err = _get_sales_token(db, config_id)
    if not token:
        return fail(err or "获取销管Token失败", 400)
    return ok({"token": token}, "获取销管Token成功并已写入环境变量")


def _extract_records(resp):
    """从响应中提取记录列表，兼容多种分页包装结构"""
    data = resp.get("data", {})
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("records", "list", "rows", "items", "result", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        # data 本身可能就是单条记录
        if data:
            return [data]
    return []


def _first_field(records, *keys):
    """从记录列表的第一条记录中按多个候选 key 取值"""
    if not records:
        return ""
    first = records[0] if isinstance(records[0], dict) else {}
    for k in keys:
        v = first.get(k)
        if v not in (None, "", []):
            return v
    return ""


@router.post("/audit-sales-order")
def oms_audit_sales_order(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """查询并审核销售订单。"""
    sales_url = get_decrypted_value(db, config_id, "sales_url") or ""
    order_no = _normalize_order_no(payload.get("orderNo", ""))
    if not sales_url:
        return fail("环境变量缺少 sales_url", 400)
    if not order_no:
        return fail("销售订单号不能为空", 400)

    try:
        token, err = _get_sales_token(db, config_id)
        if not token:
            return fail(err or "获取销管Token失败", 400)

        resource_code = "yhd-crm-orderManage-saleOrder"
        query_url = f"{sales_url.rstrip('/')}/order/api/order/queryOrderAndDetail?{urllib.parse.urlencode({'orderNo': order_no})}"
        req = urllib.request.Request(query_url, method="GET")
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("X-Resource-Code", resource_code)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                query_raw = resp.read().decode("utf-8")
                query_resp = json.loads(query_raw)
            query_log = {
                "step": "queryOrderAndDetail",
                "method": "GET",
                "url": query_url,
                "headers": {"Authorization": "Bearer <redacted>", "X-Resource-Code": resource_code},
                "requestBody": None,
                "status": resp.status,
                "response": query_resp,
            }
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            query_log = {
                "step": "queryOrderAndDetail",
                "method": "GET",
                "url": query_url,
                "headers": {"Authorization": "Bearer <redacted>", "X-Resource-Code": resource_code},
                "requestBody": None,
                "status": e.code,
                "response": err_body,
            }
            return fail(f"查询销售订单接口失败({e.code})，完整调用记录: {json.dumps(query_log, ensure_ascii=False)}", 400, {"apiLogs": [query_log]})
        if query_resp.get("rt_code") != 0 or not isinstance(query_resp.get("data"), dict):
            query_log["status"] = query_resp.get("rt_code")
            return fail(query_resp.get("rt_msg") or "查询销售订单失败", 400, {"apiLogs": [query_log]})
        # 成功时统一用业务码 rt_code(=0) 作为状态，与 update/agree 步骤保持一致，前端按 0 判定成功
        query_log["status"] = query_resp.get("rt_code")

        order = query_resp["data"].get("order") or {}
        order_id = order.get("id")
        if not order_id:
            return fail("查询销售订单成功，但响应中缺少订单ID", 400)

        # 构造 detailList：对查询响应的 details 进行字段转换
        raw_details = query_resp["data"].get("details") or []
        detail_list = []
        for idx, d in enumerate(raw_details, 1):
            item = dict(d)
            # autoid / sourceAutoid / customerOrderAutoid 转为整数
            for k in ("autoid", "sourceAutoid", "customerOrderAutoid"):
                try:
                    item[k] = int(item.get(k) or 0)
                except (TypeError, ValueError):
                    item[k] = 0
            # null 值字段改为默认整数 0
            for k in ("outboundOrderAutoid", "originalSoNoAutoid", "customerSourceAutoid"):
                if item.get(k) is None:
                    item[k] = 0
            # 新增 index 和 oldAppendix 字段
            item["index"] = idx
            item["oldAppendix"] = None
            detail_list.append(item)

        update_body = dict(order)
        update_body.update({
            "fileVOList": [
                {
                    "fileId": "2136643975739285506",
                    "fileName": "MNBCX01-261216_02C1.pdf",
                    "fileSourceType": 1,
                    "isDelete": 0,
                    "isAdd": True,
                }
            ],
            "soOrderDetailVOList": order.get("soOrderDetailVOList"),
            "detailTotalAmount": order.get("detailTotalAmount", order.get("totalAmount", 0)),
            "totalPcsUntaxPrice": order.get("totalPcsUntaxPrice", 0),
            "totalPcsTaxPrice": order.get("totalPcsTaxPrice", 0),
            "totalQuantity": order.get("totalQuantity", 0),
            "isContinue": False,
            "quantitySummation": order.get("totalQuantity", 0),
            "detailList": detail_list,
            "isStartProcess": True,
        })
        update_url = f"{sales_url.rstrip('/')}/order/api/order/update"
        update_log = {
            "step": "orderUpdate",
            "method": "POST",
            "url": update_url,
            "headers": {"Authorization": "Bearer <redacted>", "X-Resource-Code": resource_code},
            "requestBody": update_body,
        }
        try:
            update_resp = _sales_call_api(sales_url, "order/api/order/update", update_body, token, resource_code)
            update_log["response"] = update_resp
        except urllib.error.HTTPError as e:
            update_log["status"] = e.code
            update_log["response"] = e.read().decode("utf-8", errors="replace")
            return fail(f"更新销售订单接口HTTP失败({e.code})", 400, {"apiLogs": [query_log, update_log]})
        except Exception as e:
            update_log["response"] = str(e)
            return fail(f"更新销售订单请求异常: {e}", 500, {"apiLogs": [query_log, update_log]})
        update_log["status"] = update_resp.get("rt_code")
        if update_resp.get("rt_code") != 0:
            return fail(update_resp.get("rt_msg") or "更新销售订单失败", 400, {"apiLogs": [query_log, update_log]})
        agree_body = {"ids": [order_id]}
        agree_url = f"{sales_url.rstrip('/')}/order/api/order/agree"
        agree_log = {
            "step": "orderAgree",
            "method": "POST",
            "url": agree_url,
            "headers": {"Authorization": "Bearer <redacted>", "X-Resource-Code": resource_code},
            "requestBody": agree_body,
        }
        try:
            agree_resp = _sales_call_api(sales_url, "order/api/order/agree", agree_body, token, resource_code)
            agree_log["response"] = agree_resp
        except urllib.error.HTTPError as e:
            agree_log["status"] = e.code
            agree_log["response"] = e.read().decode("utf-8", errors="replace")
            return fail(f"审核销售订单接口HTTP失败({e.code})", 400, {"apiLogs": [query_log, update_log, agree_log]})
        except Exception as e:
            agree_log["response"] = str(e)
            return fail(f"审核销售订单请求异常: {e}", 500, {"apiLogs": [query_log, update_log, agree_log]})
        agree_log["status"] = agree_resp.get("rt_code")
        if agree_resp.get("rt_code") != 0:
            return fail(agree_resp.get("rt_msg") or "审核销售订单失败", 400, {"apiLogs": [query_log, update_log, agree_log]})
        return ok({"orderNo": order_no, "apiLogs": [query_log, update_log, agree_log]}, f"销售订单：{order_no}，审核成功")
    except Exception as e:
        return fail(f"审核销售订单异常: {str(e)}", 500)


@router.post("/audit-delivery-notice")
def oms_audit_delivery_notice(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """审核发货单：按销售订单号查询待审核发货单并完成审核。

    前端入参：{"orderNo": "YHDSO-202610130070"}

    链路：
    1. 销管数据库(env_db_configs 中名称=销管数据库-UAT)查询待审核发货单：
       sd_delivery_notice(order_no=?, review_status='UNDER_REVIEW')
       关联 t_flow_history(bill_no, is_handle=1) 取审核人 handler
    2. 取 handler 首个工号，用「dgyhd_工号 + 固定密码」刷新销管 Token
    3. 携带 Token 调用发货单审核接口完成审核
    """
    order_no = _normalize_order_no(payload.get("orderNo", ""))
    if not order_no:
        return fail("销售订单号不能为空", 400)

    cfg = (
        db.query(EnvDbConfig)
        .filter(EnvDbConfig.env_config_id == config_id,
                EnvDbConfig.name == SALES_DB_CONFIG_NAME)
        .order_by(EnvDbConfig.id)
        .first()
    )
    if not cfg:
        return fail(f"未找到数据库配置「{SALES_DB_CONFIG_NAME}」", 400)
    if (cfg.db_type or "mysql") != "mysql":
        return fail(f"暂不支持的数据库类型：{cfg.db_type}", 400)

    # 1. 查询待审核发货单及其审核人（合并两条 SQL 为一次关联查询）
    try:
        import pymysql
        conn = pymysql.connect(
            host=cfg.db_host, port=cfg.db_port, user=cfg.db_user,
            password=cfg.db_password, database=cfg.db_name,
            charset="utf8mb4", connect_timeout=8,
        )
    except Exception as e:
        return fail(f"连接销管数据库失败：{e}", 500)

    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT d.bill_no, d.id, f.handler "
            "FROM sd_delivery_notice d "
            "LEFT JOIN t_flow_history f ON f.bill_no = d.bill_no AND f.is_handle = 1 "
            "WHERE d.order_no = %s AND d.review_status = 'UNDER_REVIEW' "
            "ORDER BY d.id LIMIT 100",
            (order_no,),
        )
        rows = cur.fetchall()
        cur.close()
    except Exception as e:
        return fail(f"查询发货单失败：{e}", 500)
    finally:
        conn.close()

    if not rows:
        return fail("无此发货单或发货单不需要审核", 400)

    bill_no, delivery_id, handler = rows[0][0], rows[0][1], rows[0][2] or ""
    first_emp_no = str(handler).split(",")[0].strip()
    if not first_emp_no:
        return fail(f"发货单 {bill_no} 未获取到审核人工号", 400)

    # 2. 用审核人工号刷新销管 Token（账号：dgyhd_工号）
    sales_url = get_decrypted_value(db, config_id, "sales_url") or ""
    app_id = get_decrypted_value(db, config_id, "sales_appId") or ""
    password = get_decrypted_value(db, config_id, "oms_password") or ""
    if not sales_url:
        return fail("环境变量缺少 sales_url", 400)
    if not app_id:
        return fail("环境变量缺少 sales_appId", 400)
    if not password:
        return fail("环境变量缺少 oms_password", 400)

    token, err = _request_sales_token(sales_url, app_id, f"dgyhd_{first_emp_no}", password)
    if not token:
        return fail(err or "获取销管Token失败", 400)

    # 3. 调用发货单审核接口（Host 取 sales_url 的协议+域名）
    parts = urllib.parse.urlsplit(sales_url)
    agree_url = f"{parts.scheme}://{parts.netloc}{DELIVERY_AGREE_PATH}"
    agree_body = {
        "ids": [str(delivery_id)],
        "confirmedIds": [str(delivery_id)],
        "comment": DELIVERY_AGREE_COMMENT,
    }
    req = urllib.request.Request(
        agree_url, data=json.dumps(agree_body, ensure_ascii=False).encode("utf-8"), method="POST"
    )
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            agree_resp = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return fail(f"审核发货单接口HTTP失败({e.code}): {err_body[:200]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接审核发货单接口失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"审核发货单请求异常: {str(e)}", 500)

    if agree_resp.get("rt_code") != 0:
        return fail(agree_resp.get("rt_msg") or "审核发货单失败", 400,
                    {"orderNo": order_no, "billNo": bill_no, "deliveryId": str(delivery_id)})
    return ok({
        "orderNo": order_no,
        "billNo": bill_no,
        "deliveryId": str(delivery_id),
        "handler": handler,
        "agreeResp": agree_resp,
    }, f"发货单：{bill_no}，审核成功")


@router.post("/transfer-order")
def oms_transfer_order(config_id: int, payload: dict, db: Session = Depends(get_db)):
    """转销售订单：根据报价单号调用 sales_url 系列接口，最终生成销售订单

    前端入参：{"billNo": "YHDBJ-261010-00013", "region": "东莞"}

    链路：
    1. /customer/quotation/list          → 取 mainCustomerNo
    2. /customer/quotation/transferOrderDetailsPreCheck → 预检
    3. /common/getQuoteDeliveryAddress    → 取收货地址/承运商/联系人
    4. /clue/getById                      → 取客户名称/公司名称/采购人
    5. /customer/quotation/transferOrderDetails → 取明细 billNo/autoid
    6. /customer/quotation/v2/transferOrder → 生成销售订单，返回订单号
    """
    sales_url = get_decrypted_value(db, config_id, "sales_url") or ""
    if not sales_url:
        return fail("环境变量缺少 sales_url", 400)

    bill_no = str(payload.get("billNo", "")).strip()
    region = str(payload.get("region", "东莞")).strip()
    if not bill_no:
        return fail("报价单号不能为空", 400)

    company_code = "010000" if region == "东莞" else "050000"

    try:
        # 0. 刷新 sales_token（每次转单前重新获取）
        sales_token, err = _get_sales_token(db, config_id)
        if not sales_token:
            return fail(err or "获取sales_token失败", 400)

        api_logs = []  # 收集所有接口入参和响应

        # 1. 查询报价单 /sale/api/customer/quotation/list
        list_body = {
            "currentPage": 1,
            "pageSize": 30,
            "sort": {},
            "condition": {
                "isRowHeader": True,
                "billNo": bill_no,
                "noEmptyColumns": [],
                "emptyColumns": [],
            },
            "joinCondition": {},
        }
        list_resp = _sales_call_api(sales_url, "sale/api/customer/quotation/list", list_body, sales_token)
        api_logs.append({"step": "1.查询报价单 customer/quotation/list", "request": list_body, "response": list_resp})
        list_records = _extract_records(list_resp)
        if not list_records:
            return fail(f"查询报价单无记录（报价单号: {bill_no}）", 400, {"apiLogs": api_logs})

        customer_no = _first_field(list_records, "mainCustomerNo", "customerNo", "customerCode")
        if not customer_no:
            return fail("未获取到客户编号（mainCustomerNo）", 400, {"apiLogs": api_logs})

        # b/c/e接口均用 customerNo 字段
        quotation_customer_no = _first_field(list_records, "customerNo") or customer_no

        # 从报价单响应取 companyCode，映射为公司名
        quotation_company_code = _first_field(list_records, "companyCode") or ""
        company_name_map = {
            "010000": "东莞怡合达自动化股份有限公司",
            "050000": "苏州怡合达自动化科技有限公司",
        }
        company_name = company_name_map.get(quotation_company_code, "东莞怡合达自动化股份有限公司")

        # 2. a接口: /sale/api/customer/quotation/transferOrderDetailsPreCheck
        precheck_body = {"customerQuoteBillNos": [bill_no]}
        precheck_resp = _sales_call_api(sales_url, "sale/api/customer/quotation/transferOrderDetailsPreCheck", precheck_body, sales_token)
        api_logs.append({"step": "2.预检 transferOrderDetailsPreCheck", "request": precheck_body, "response": precheck_resp})
        rt_msg = precheck_resp.get("rt_msg", "")
        if rt_msg and rt_msg != "success":
            return fail(f"转单预检查失败: {rt_msg}", 400, {"apiLogs": api_logs})

        # 3. b接口: /manage/api/common/getQuoteDeliveryAddress（customerNo 取报价单 customerNo 字段）
        addr_body = {"condition": {"customerNo": quotation_customer_no}}
        addr_resp = _sales_call_api(sales_url, "manage/api/common/getQuoteDeliveryAddress", addr_body, sales_token)
        api_logs.append({"step": "3.收货地址 getQuoteDeliveryAddress", "request": addr_body, "response": addr_resp})
        addr_records = _extract_records(addr_resp)
        addr = addr_records[0] if addr_records else {}

        # 4. c接口: /manage/api/clue/getById（customerNo 取报价单 customerNo 字段）
        clue_body = {"customerNo": quotation_customer_no, "companyCode": company_code}
        clue_resp = _sales_call_api(sales_url, "manage/api/clue/getById", clue_body, sales_token)
        api_logs.append({"step": "4.客户信息 clue/getById", "request": clue_body, "response": clue_resp})
        clue_records = _extract_records(clue_resp)
        clue = clue_records[0] if clue_records else {}
        # contactName/mobilePhone 在 liaisonInfoVOList 内
        liaison_list = clue.get("liaisonInfoVOList") or []
        liaison = liaison_list[0] if liaison_list else {}

        # 5. d接口: /sale/api/customer/quotation/transferOrderDetails
        details_body = {
            "currentPage": 1,
            "pageSize": 10000,
            "condition": {"customerQuoteBillNos": [bill_no]},
            "sort": {},
        }
        details_resp = _sales_call_api(sales_url, "sale/api/customer/quotation/transferOrderDetails", details_body, sales_token)
        api_logs.append({"step": "5.明细 transferOrderDetails", "request": details_body, "response": details_resp})
        detail_records = _extract_records(details_resp)

        # 6. e接口: /customer/quotation/v2/transferOrder
        today = datetime.now()
        demand_date = (today + timedelta(days=7)).strftime("%Y-%m-%d")
        date_str = today.strftime("%Y%m%d")
        serial = str(int(time.time()))[-3:]
        customer_order_no = f"客户订单号{date_str}{serial}"

        # 组装 saleQuotationQueryVOList
        vo_list = []
        for rec in detail_records:
            vo_list.append({
                "billNo": rec.get("billNo", bill_no),
                "autoid": str(rec.get("autoid", rec.get("id", ""))),
                "returnDeadline": rec.get("returnDeadline"),
                "customerDemandDate": demand_date,
            })
        if not vo_list:
            vo_list = [{
                "billNo": bill_no,
                "autoid": "1",
                "returnDeadline": None,
                "customerDemandDate": demand_date,
            }]

        # 组装 e接口入参，字段优先从上游接口取，取不到用固定默认值
        transfer_body = {
            "isSplit": "1",
            "orderType": "STANDARD_ORDER",
            "nonFormalOrder": "2",
            "deliveryMethod": "EXPRESS",
            "valueTaking": 1,
            "customerNo": quotation_customer_no,
            "customerName": clue.get("customerName") or _first_field(list_records, "customerName") or "迅得东莞",
            "companyCode": company_name,
            "billNo": bill_no,
            "customerQuoteBillNos": [bill_no],
            "purchaser": liaison.get("contactName") or "张晓平",
            "purchaserPhone": liaison.get("mobilePhone") or "13988884600",
            "customerOrderNo": customer_order_no,
            "arrivalAddress": addr.get("arrivalAddress") or addr.get("address") or "东莞市东部工业园常平园区第三工业小区纬四路5号",
            "arrivalProvince": addr.get("arrivalProvince") or addr.get("province") or "广东省",
            "arrivalCity": addr.get("arrivalCity") or addr.get("city") or "东莞市",
            "arrivalCounty": addr.get("arrivalCounty") or addr.get("county") or addr.get("district") or "常平镇",
            "carrierDesignation": str(addr.get("carrierDesignation") or addr.get("carrierCode") or "2"),
            "carrierName": addr.get("carrierName") or addr.get("carrier") or "汇森速运",
            "contact": addr.get("contact") or addr.get("contactName") or "郭福義",
            "contactPhone": addr.get("contactPhone") or addr.get("phone") or "13588885188/0769-83552928-533",
            "addressAutoId": str(addr.get("addressAutoId") or addr.get("autoid") or addr.get("id") or "1"),
            "saleQuotationQueryVOList": vo_list,
        }

        transfer_resp = _sales_call_api(sales_url, "sale/api/customer/quotation/v2/transferOrder", transfer_body, sales_token)
        api_logs.append({"step": "6.转单 v2/transferOrder", "request": transfer_body, "response": transfer_resp})

        # 提取订单号，兼容 data 为字符串或对象；上游可能返回“订单号：YHDSO-xxx”，统一清洗为纯单号
        order_data = transfer_resp.get("data")
        if isinstance(order_data, dict):
            raw_order_no = order_data.get("orderNo") or order_data.get("billNo") or order_data.get("code") or ""
        else:
            raw_order_no = order_data or ""
        order_no = _normalize_order_no(raw_order_no)

        if order_no:
            return ok({"orderNo": order_no, "transferBody": transfer_body, "apiLogs": api_logs}, f"转销售订单成功: {order_no}")
        return fail(f"转销售订单未获取到订单号（响应: {json.dumps(transfer_resp, ensure_ascii=False)[:300]}）", 400, {"transferBody": transfer_body, "apiLogs": api_logs})

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        return fail(f"接口返回错误({e.code}): {err_body[:300]}", 400)
    except urllib.error.URLError as e:
        return fail(f"连接接口失败: {str(e)}", 500)
    except Exception as e:
        return fail(f"转销售订单异常: {str(e)}", 500)

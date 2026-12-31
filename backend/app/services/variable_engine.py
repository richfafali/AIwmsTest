"""变量引擎：占位符替换 / 路径提取 / 内置函数

变量作用域（后者覆盖前者）：全局环境变量 -> 环境变量 -> 场景私有变量 -> 运行时提取变量。
占位符语法：${var}、${var.a.b[0]}、${$rand(6)}、${$timestamp()}、${$uuid()}；
接口调试同时支持 Postman 风格的 {{var}}（未找到时保留原样，便于原样透传）。
"""
import re
import random
import time
import uuid
from sqlalchemy.orm import Session
from ..models.env_variable import EnvVariable
from ..models.env_config import EnvConfig
from ..core.crypto import decrypt

PLACEHOLDER = re.compile(r"\$\{([^}]+)\}")
BRACE_PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
FUNC = re.compile(r"\$(\w+)\(([^)]*)\)")
TOKEN = re.compile(r"[^.\[\]]+")


def _val(item: EnvVariable):
    return decrypt(item.var_value) if item.is_encrypted else item.var_value


def build_context(db: Session, env_config_id=None, private=None, extra=None) -> dict:
    """构建变量上下文：全局变量 -> 环境变量 -> 私有变量 -> 运行时变量"""
    ctx = {}
    # 全局变量（env_config_id 为 NULL）
    for v in db.query(EnvVariable).filter(EnvVariable.env_config_id.is_(None)).all():
        ctx[v.var_key] = _val(v)
    # 指定环境的变量
    if env_config_id:
        for v in db.query(EnvVariable).filter(EnvVariable.env_config_id == env_config_id).all():
            ctx[v.var_key] = _val(v)
        cfg = db.query(EnvConfig).filter(EnvConfig.id == env_config_id).first()
        if cfg and cfg.base_url:
            ctx["base_url"] = cfg.base_url
        if cfg:
            ctx["env_name"] = cfg.name
            ctx["env_type"] = cfg.env_type
    if private:
        ctx.update(private)
    if extra:
        ctx.update(extra)
    return ctx


def _builtin(name: str, arg: str) -> str:
    if name == "rand":
        n = int(arg) if arg and arg.isdigit() else 6
        return "".join(random.choices("0123456789", k=n))
    if name == "timestamp":
        return str(int(time.time() * 1000))
    if name == "uuid":
        return uuid.uuid4().hex
    return ""


def _get_path(data, path: str):
    """按点/下标路径取值，如 data.list[0].id"""
    path = (path or "").strip()
    if path.startswith("resp."):
        path = path[5:]
    cur = data
    for t in TOKEN.findall(path):
        if isinstance(cur, dict):
            cur = cur.get(t)
        elif isinstance(cur, list):
            try:
                cur = cur[int(t)]
            except (ValueError, IndexError):
                return None
        else:
            return None
        if cur is None:
            return None
    return cur


def _eval_expr(expr: str, ctx: dict):
    expr = (expr or "").strip()
    m = FUNC.fullmatch(expr)
    if m:
        return _builtin(m.group(1), m.group(2))
    return _get_path(ctx, expr)


def resolve(text, ctx: dict):
    """替换字符串中的占位符与内置函数

    - {{var}}：未找到时保留原样（接口调试可原样透传给后端）
    - ${var}：未找到时替换为空串（保持原有行为）
    """
    if text is None or not isinstance(text, str):
        return text

    def repl_brace(m):
        v = _eval_expr(m.group(1), ctx)
        return m.group(0) if v is None else str(v)

    s = BRACE_PLACEHOLDER.sub(repl_brace, text)

    def repl(m):
        v = _eval_expr(m.group(1), ctx)
        return "" if v is None else str(v)

    s = PLACEHOLDER.sub(repl, s)
    s = FUNC.sub(lambda m: _builtin(m.group(1), m.group(2)), s)
    return s


def resolve_obj(obj, ctx: dict):
    """递归替换 dict/list/str 中的占位符"""
    if isinstance(obj, str):
        return resolve(obj, ctx)
    if isinstance(obj, dict):
        return {k: resolve_obj(v, ctx) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve_obj(v, ctx) for v in obj]
    return obj


def extract_json(resp_json, rules, ctx: dict) -> dict:
    """按提取规则把响应字段写入上下文"""
    out = {}
    for r in (rules or []):
        if not isinstance(r, dict):
            continue
        name = r.get("name")
        path = r.get("path") or r.get("expr")
        if not name or not path:
            continue
        val = _get_path(resp_json, path)
        if val is not None:
            out[name] = val
            ctx[name] = val
    return out

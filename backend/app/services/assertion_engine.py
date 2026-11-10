"""断言引擎

支持断言类型（字段 type）：
- status   状态码断言：operator('=','!=','>=','<=','>','<')，expected 为数字
- json     JSON 字段断言：target 为路径，operator('exists','not_exists','=','!=','contains','regex')，expected 为期望值
- text     响应文本断言：operator('contains','not_contains','regex')，expected 为文本
- time     响应耗时断言：operator('<=','<','>=','>')，expected 为毫秒
- script   自定义脚本断言（当前版本不支持 JS 引擎，标记为跳过通过）
"""
import re
from .variable_engine import _get_path

_NUM_OPS = {
    "=": lambda a, b: a == b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
}


def _to_num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _compare_num(op, actual, expected):
    fn = _NUM_OPS.get(op)
    if fn is None:
        return False, f"不支持的运算符: {op}"
    a, b = _to_num(actual), _to_num(expected)
    if a is None or b is None:
        return False, f"数值转换失败: {actual} {op} {expected}"
    return fn(a, b), f"{actual} {op} {expected}"


def run_assertions(rules, resp_status, resp_text, resp_json, time_ms) -> list:
    """执行断言，返回结果列表 [{type, target, operator, expected, actual, pass, message}]"""
    results = []
    for r in (rules or []):
        if not isinstance(r, dict):
            continue
        rtype = (r.get("type") or "json").lower()
        op = r.get("operator") or "="
        expected = r.get("expected")
        target = r.get("target")
        passed = False
        actual = None
        message = ""

        if rtype == "status":
            actual = resp_status
            passed, message = _compare_num(op, actual, expected if expected is not None else 200)

        elif rtype == "time":
            actual = time_ms
            passed, message = _compare_num(op or "<=", actual, expected if expected is not None else 3000)

        elif rtype == "json":
            actual = _get_path(resp_json if resp_json is not None else {}, target)
            if op in ("exists", "not_exists"):
                exists = actual is not None
                passed = exists if op == "exists" else (not exists)
                message = f"字段{'存在' if exists else '不存在'}"
            elif op == "contains":
                passed = actual is not None and str(expected) in str(actual)
                message = f"{actual} 包含 {expected}"
            elif op == "regex":
                passed = actual is not None and re.search(str(expected), str(actual)) is not None
                message = f"{actual} 匹配 {expected}"
            elif op in ("=", "==", "!="):
                if op in ("=", "=="):
                    passed = str(actual) == str(expected)
                else:
                    passed = str(actual) != str(expected)
                message = f"{actual} {op} {expected}"
            else:
                passed, message = _compare_num(op, actual, expected)

        elif rtype == "text":
            text = resp_text or ""
            if op == "not_contains":
                passed = str(expected) not in text
                message = f"响应文本{'不包含' if passed else '包含'} {expected}"
            elif op == "regex":
                passed = re.search(str(expected), text) is not None
                message = f"响应文本匹配 {expected}"
            else:  # contains
                actual = str(expected)
                passed = str(expected) in text
                message = f"响应文本{'包含' if passed else '不包含'} {expected}"

        elif rtype == "script":
            # 当前版本不引入 JS 引擎，脚本断言占位通过
            passed = True
            message = "脚本断言（当前版本未启用，按通过处理）"

        else:
            passed = True
            message = f"未知断言类型 {rtype}，按通过处理"

        results.append({
            "type": rtype,
            "target": target,
            "operator": op,
            "expected": expected,
            "actual": actual,
            "pass": passed,
            "message": message,
        })
    return results

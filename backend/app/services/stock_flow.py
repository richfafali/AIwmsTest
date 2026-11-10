"""主力资金流向监控（新浪财经口径）

数据源：
  排行榜 MoneyFlow.ssl_bkzj_ssggzj —— 按主力净流入（netamount）排序，分页取前 N 只
  明细   MoneyFlow.ssi_ssfx_flzjtj —— 单只股票按单笔金额分级：
         r0 特大单 / r1 大单 / r2 中单 / r3 小单（in / out）

主力净流入 = 特大单净流入 + 大单净流入；主力净占比 = 主力净流入 / 成交额。
排行榜只提供特大单净流入，因此对前 N 只做一次明细补全拿到「大单」。
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

RANK_URL = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssl_bkzj_ssggzj"
DETAIL_URL = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssi_ssfx_flzjtj"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://finance.sina.com.cn/",
}

CACHE_TTL = 60       # 结果缓存（秒）
WORKERS = 16         # 明细并发

_lock = threading.Lock()
_cache = {"ts": 0.0, "limit": 0, "rows": []}


def _f(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v):
    return round(v, 2) if v is not None else None


def _fetch_rank(limit: int) -> list:
    items = []
    pages = (limit + 99) // 100
    for page in range(1, pages + 1):
        try:
            resp = requests.get(RANK_URL, params={
                "page": page, "num": 100, "sort": "netamount", "asc": 0, "bankuai": "",
            }, headers=HEADERS, timeout=10)
            rows = resp.json() or []
        except Exception:
            break
        items.extend(rows)
        if len(rows) < 100:
            break
    return items[:limit]


def _fetch_detail(symbol: str) -> dict:
    """单只股票资金流向明细（特大单 / 大单净流入）"""
    try:
        resp = requests.get(DETAIL_URL, params={"daima": symbol}, headers=HEADERS, timeout=8)
        d = resp.json() or {}
    except Exception:
        return {}
    r0_in, r0_out = _f(d.get("r0_in"), 0.0), _f(d.get("r0_out"), 0.0)
    r1_in, r1_out = _f(d.get("r1_in")), _f(d.get("r1_out"))
    super_net = r0_in - r0_out
    large_net = (r1_in - r1_out) if r1_in is not None and r1_out is not None else None
    main_net = _f(d.get("netamount"))
    if main_net is None:
        main_net = super_net + (large_net or 0.0)
    return {
        "super_net": super_net,
        "large_net": large_net,
        "main_net": main_net,
        "price": _f(d.get("trade")),
        "change_pct": (_f(d.get("changeratio")) or 0.0) * 100,
    }


def _build(limit: int) -> list:
    rank = _fetch_rank(limit)
    if not rank:
        return []

    def enrich(r):
        symbol = (r.get("symbol") or "").strip().lower()
        market, code = symbol[:2], symbol[2:]
        detail = _fetch_detail(symbol)
        main_net = detail.get("main_net")
        if main_net is None:
            main_net = _f(r.get("netamount"))
        super_net = detail.get("super_net")
        if super_net is None:
            super_net = _f(r.get("r0_net"))
        ratio = _f(r.get("ratioamount"))
        return {
            "market": market, "code": code,
            "name": (r.get("name") or "").strip(),
            "price": _r(detail.get("price") if detail.get("price") else _f(r.get("trade"))),
            "change_pct": _r(detail.get("change_pct") if detail else (_f(r.get("changeratio")) or 0.0) * 100),
            "main_net": _r(main_net),
            "super_net": _r(super_net),
            "large_net": _r(detail.get("large_net")),
            "main_ratio": _r(ratio * 100) if ratio is not None else None,
        }

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        rows = list(ex.map(enrich, rank))
    rows.sort(key=lambda x: x["main_net"] or 0, reverse=True)
    return rows


def snapshot(limit: int = 200, refresh: bool = False) -> dict:
    """主力资金进场榜（按主力净流入降序）"""
    now = time.time()
    with _lock:
        if (not refresh and _cache["rows"] and _cache["limit"] >= limit
                and now - _cache["ts"] < CACHE_TTL):
            rows = _cache["rows"][:limit]
            return {"rows": rows, "count": len(rows),
                    "at": time.strftime("%H:%M:%S", time.localtime(_cache["ts"])), "cached": True}
    rows = _build(limit)
    if rows:
        with _lock:
            _cache.update(ts=time.time(), limit=limit, rows=rows)
    with _lock:
        at = time.strftime("%H:%M:%S", time.localtime(_cache["ts"])) if _cache["rows"] else ""
    return {"rows": rows, "count": len(rows), "at": at, "cached": False}

"""全市场策略选股扫描

数据源：
  股票池：新浪 Market_Center.getHQNodeData（沪深A股，剔除创业板 300/301）
  K线：腾讯 proxy.finance.qq.com newfqkline 前复权日K（失败时回退新浪 K 线）

评分算法与前端 frontend/src/utils/stockTech.js 保持一致：
均线排列 / 中期趋势 / MACD / KDJ / RSI / BOLL / 量能 / 20日位置 共 8 项信号，
基准 50 分，叠加信号分值后归一化到 0-100。

全市场约 3800 只股票，采用 24 线程并发抓取，一次完整扫描约 20-30 秒，
因此以「后台任务 + 前端轮询进度」的方式提供，结果缓存 5 分钟。
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

LIST_URL = "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
QQ_KLINE_URL = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
SINA_KLINE_URL = "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://gu.qq.com/",
}
SINA_HEADERS = {**HEADERS, "Referer": "https://finance.sina.com.cn/"}

BAR_LIMIT = 100          # 日K根数（需覆盖 MA60 与近60日回撤）
WORKERS = 24             # K线抓取并发
MARKET_TTL = 6 * 3600    # 股票池缓存（6 小时）
SNAPSHOT_TTL = 300       # 扫描结果缓存（5 分钟）

_market_cache = {"ts": 0.0, "items": []}
_lock = threading.Lock()
_state = {
    "state": "idle", "total": 0, "scanned": 0, "failed": 0,
    "rows": [], "started_ts": 0.0, "finished_ts": 0.0, "error": "",
}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _r(v, digits=3):
    return round(v, digits) if v is not None else None


def _fmt_ts(ts: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(ts)) if ts else ""


# ===================== 股票池 =====================
def _fetch_market() -> list:
    """沪深A股列表（剔除创业板 300/301），缓存 6 小时"""
    now = time.time()
    with _lock:
        if _market_cache["items"] and now - _market_cache["ts"] < MARKET_TTL:
            return list(_market_cache["items"])

    items = []
    for page in range(1, 80):
        params = {"page": page, "num": 100, "sort": "symbol", "asc": 1,
                  "node": "hs_a", "symbol": "", "_s_r_a": "page"}
        try:
            resp = requests.get(LIST_URL, params=params, headers=HEADERS, timeout=10)
            rows = resp.json()
        except Exception:
            break
        if not rows:
            break
        for r in rows:
            symbol = (r.get("symbol") or "").strip().lower()
            code = (r.get("code") or "").strip()
            market = symbol[:2]
            # 仅沪深A股；剔除创业板（300/301）
            if market not in ("sh", "sz") or not code.isdigit():
                continue
            if code.startswith(("300", "301")):
                continue
            price = _num(r.get("trade"))
            items.append({
                "market": market, "code": code, "symbol": symbol,
                "name": (r.get("name") or "").strip(),
                "price": price if price else None,
                "change_pct": _num(r.get("changepercent")),
            })
        if len(rows) < 100:
            break

    if items:
        with _lock:
            _market_cache.update(ts=now, items=items)
    return list(items)


# ===================== K线 =====================
def _parse_qq_rows(rows: list) -> list:
    out = []
    for r in rows:
        if not isinstance(r, list) or len(r) < 6:
            continue
        o, c, h, l, v = (_num(r[1]), _num(r[2]), _num(r[3]), _num(r[4]), _num(r[5]))
        if None in (o, c, h, l):
            continue
        out.append({"date": str(r[0]), "open": o, "close": c, "high": h, "low": l,
                    "volume": v or 0.0})
    return out


def _parse_sina_rows(text: str) -> list:
    start, end = text.find("("), text.rfind(")")
    if start < 0 or end <= start:
        return []
    try:
        rows = json.loads(text[start + 1:end])
    except Exception:
        return []
    out = []
    for r in rows or []:
        o, c, h, l, v = (_num(r.get("open")), _num(r.get("close")),
                         _num(r.get("high")), _num(r.get("low")), _num(r.get("volume")))
        if None in (o, c, h, l):
            continue
        out.append({"date": str(r.get("day") or ""), "open": o, "close": c,
                    "high": h, "low": l, "volume": v or 0.0})
    return out


def _fetch_kline(symbol: str) -> list:
    """前复权日K：腾讯优先，失败回退新浪"""
    for attempt in range(2):
        try:
            resp = requests.get(
                QQ_KLINE_URL,
                params={"param": "%s,day,,,%d,qfq" % (symbol, BAR_LIMIT)},
                headers=HEADERS, timeout=8,
            )
            if resp.status_code == 200:
                data = (resp.json().get("data") or {}).get(symbol) or {}
                items = _parse_qq_rows(data.get("qfqday") or data.get("day") or [])
                if items:
                    return items
        except Exception:
            pass
        if attempt == 0:
            time.sleep(0.2)
    try:
        resp = requests.get(
            SINA_KLINE_URL,
            params={"symbol": symbol, "scale": 240, "ma": "no", "datalen": BAR_LIMIT},
            headers=SINA_HEADERS, timeout=8,
        )
        if resp.status_code == 200:
            return _parse_sina_rows(resp.text)
    except Exception:
        pass
    return []


# ===================== 指标计算（与前端一致） =====================
def _ma(values: list, n: int) -> list:
    out, total = [], 0.0
    for i, v in enumerate(values):
        total += v
        if i >= n:
            total -= values[i - n]
        out.append(total / n if i >= n - 1 else None)
    return out


def _ema(values: list, n: int) -> list:
    k = 2.0 / (n + 1)
    out, prev = [], None
    for v in values:
        prev = v if prev is None else v * k + prev * (1 - k)
        out.append(prev)
    return out


def _cross(a: list, b: list, lookback: int = 5) -> str:
    n = min(len(a), len(b))
    low = max(0, n - 1 - lookback)
    for i in range(n - 1, low, -1):
        a0, b0, a1, b1 = a[i - 1], b[i - 1], a[i], b[i]
        if None in (a0, b0, a1, b1):
            continue
        if a0 <= b0 and a1 > b1:
            return "+"
        if a0 >= b0 and a1 < b1:
            return "-"
    return ""


def _volume_ratio(items: list):
    if len(items) < 6:
        return None
    prevs = items[-6:-1]
    avg = sum(i["volume"] for i in prevs) / len(prevs)
    return items[-1]["volume"] / avg if avg > 0 else None


def _indicators(items: list) -> dict:
    c = [i["close"] for i in items]
    h = [i["high"] for i in items]
    l = [i["low"] for i in items]

    ma20 = _ma(c, 20)
    ema12, ema26 = _ema(c, 12), _ema(c, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = _ema(dif, 9)

    k_list, d_list, j_list = [], [], []
    k_prev = d_prev = 50.0
    for i in range(len(c)):
        start = max(0, i - 8)
        hh = max(h[start:i + 1])
        ll = min(l[start:i + 1])
        rsv = 50.0 if hh == ll else (c[i] - ll) / (hh - ll) * 100
        k_prev = (2 * k_prev + rsv) / 3
        d_prev = (2 * d_prev + k_prev) / 3
        k_list.append(k_prev)
        d_list.append(d_prev)
        j_list.append(3 * k_prev - 2 * d_prev)

    rsi = []
    avg_gain = avg_loss = 0.0
    for i in range(len(c)):
        if i == 0:
            rsi.append(50.0)
            continue
        diff = c[i] - c[i - 1]
        gain, loss = max(diff, 0.0), max(-diff, 0.0)
        if i <= 5:
            avg_gain = (avg_gain * (i - 1) + gain) / i
            avg_loss = (avg_loss * (i - 1) + loss) / i
        else:
            avg_gain = (avg_gain * 5 + gain) / 6
            avg_loss = (avg_loss * 5 + loss) / 6
        rsi.append(100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss))

    boll_up, boll_low = [], []
    for i in range(len(c)):
        mid = ma20[i]
        if mid is None:
            boll_up.append(None)
            boll_low.append(None)
            continue
        sq = sum((c[j] - mid) ** 2 for j in range(i - 19, i + 1))
        std = (sq / 20) ** 0.5
        boll_up.append(mid + 2 * std)
        boll_low.append(mid - 2 * std)

    return {
        "ma5": _ma(c, 5), "ma10": _ma(c, 10), "ma20": ma20, "ma60": _ma(c, 60),
        "dif": dif, "dea": dea, "k": k_list, "d": d_list, "j": j_list,
        "rsi6": rsi, "boll_up": boll_up, "boll_mid": ma20, "boll_low": boll_low,
    }


def _signals(items: list, ind: dict) -> list:
    """返回 8 项信号（status / score），与前端 buildSignals 口径一致"""
    if len(items) < 20:
        return []
    c = items[-1]["close"]
    last = items[-1]
    out = []

    m5, m10, m20, m60 = ind["ma5"][-1], ind["ma10"][-1], ind["ma20"][-1], ind["ma60"][-1]
    if None not in (m5, m10, m20):
        bull = m5 > m10 > m20
        bear = m5 < m10 < m20
        out.append({"status": "bull" if bull else "bear" if bear else "neutral",
                    "score": 18 if bull else -18 if bear else 0})

    if m60 is not None:
        above = c >= m60
        out.append({"status": "bull" if above else "bear", "score": 8 if above else -8})

    dif, dea = ind["dif"][-1], ind["dea"][-1]
    if dif is not None and dea is not None:
        cross = _cross(ind["dif"], ind["dea"])
        score = 4 if dif > dea else -4
        status = "bull" if dif > dea else "bear"
        if cross == "+":
            score, status = 15, "bull"
        elif cross == "-":
            score, status = -15, "bear"
        out.append({"status": status, "score": score})

    k_val, d_val, j_val = ind["k"][-1], ind["d"][-1], ind["j"][-1]
    if k_val is not None and j_val is not None:
        score = 5 if k_val > d_val else -5
        status = "bull" if k_val > d_val else "bear"
        if j_val > 100:
            score, status = -10, "bear"
        elif j_val < 20:
            score, status = 10, "bull"
        out.append({"status": status, "score": score})

    rsi = ind["rsi6"][-1]
    if rsi is not None:
        score, status = 0, "neutral"
        if rsi > 80:
            score, status = -8, "bear"
        elif rsi > 70:
            score, status = -4, "bear"
        elif rsi < 20:
            score, status = 8, "bull"
        elif rsi < 30:
            score, status = 4, "bull"
        out.append({"status": status, "score": score})

    b_up, b_low, b_mid = ind["boll_up"][-1], ind["boll_low"][-1], ind["boll_mid"][-1]
    if None not in (b_up, b_low, b_mid):
        score = 2 if c > b_mid else -2
        status = "bull" if c > b_mid else "bear"
        if c > b_up:
            score, status = -6, "bear"
        elif c < b_low:
            score, status = 6, "bull"
        out.append({"status": status, "score": score})

    vr = _volume_ratio(items)
    if vr is not None:
        up = last["close"] >= last["open"]
        score, status = 0, "neutral"
        if vr > 1.5:
            score = 8 if up else -8
            status = "bull" if up else "bear"
        elif vr < 0.6:
            score, status = -2, "neutral"
        out.append({"status": status, "score": score})

    win20 = items[-20:]
    hi20 = max(i["high"] for i in win20)
    lo20 = min(i["low"] for i in win20)
    if c >= hi20 * 0.995:
        out.append({"status": "bull", "score": 6})
    elif c <= lo20 * 1.005:
        out.append({"status": "bear", "score": -6})
    else:
        out.append({"status": "neutral", "score": 0})

    return out


def _score(signals: list) -> int:
    if not signals:
        return 0
    raw = 50 + sum(s["score"] for s in signals)
    return max(0, min(100, int(round(raw))))


def _change_pct(items: list, days: int):
    if len(items) < 2:
        return None
    base = items[max(0, len(items) - 1 - days)]["close"]
    last = items[-1]["close"]
    return (last / base - 1) * 100 if base > 0 else None


def _max_drawdown(items: list, days: int = 60):
    if not items:
        return None
    peak, mdd = float("-inf"), 0.0
    for i in items[-days:]:
        peak = max(peak, i["close"])
        if peak > 0:
            mdd = min(mdd, (i["close"] / peak - 1) * 100)
    return mdd


# ===================== 扫描任务 =====================
def _build_row(meta: dict):
    items = _fetch_kline(meta["symbol"])
    if len(items) < 20:
        return None
    signals = _signals(items, _indicators(items))
    if not signals:
        return None
    last, prev = items[-1], items[-2]
    change_pct = (last["close"] / prev["close"] - 1) * 100 if prev["close"] > 0 else None
    return {
        "market": meta["market"], "code": meta["code"], "name": meta["name"],
        "price": _r(last["close"]),
        "change_pct": _r(change_pct),
        "score": _score(signals),
        "chg10": _r(_change_pct(items, 10)),
        "chg20": _r(_change_pct(items, 20)),
        "chg30": _r(_change_pct(items, 30)),
        "chg60": _r(_change_pct(items, 60)),
        "mdd": _r(_max_drawdown(items, 60)),
        "bullCount": sum(1 for s in signals if s["status"] == "bull"),
        "sigTotal": len(signals),
    }


def _run_scan():
    try:
        pool = _fetch_market()
        with _lock:
            _state["total"] = len(pool)
        rows, scanned, failed = [], 0, 0
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futures = [ex.submit(_build_row, m) for m in pool]
            for fut in as_completed(futures):
                try:
                    row = fut.result()
                except Exception:
                    row = None
                scanned += 1
                if row is None:
                    failed += 1
                else:
                    rows.append(row)
                if scanned % 20 == 0:
                    with _lock:
                        _state["scanned"] = scanned
                        _state["failed"] = failed
        rows.sort(key=lambda r: r["score"], reverse=True)
        with _lock:
            _state.update(state="done", scanned=scanned, failed=failed,
                          rows=rows, finished_ts=time.time())
    except Exception as exc:  # noqa
        with _lock:
            _state.update(state="error", error=str(exc), finished_ts=time.time())


def start(force: bool = False) -> dict:
    """启动全市场扫描；运行中或缓存未过期时直接返回当前进度"""
    now = time.time()
    with _lock:
        if _state["state"] == "running":
            return _snapshot_locked()
        if not force and _state["state"] == "done" and now - _state["finished_ts"] < SNAPSHOT_TTL:
            return _snapshot_locked()
        _state.update(state="running", total=0, scanned=0, failed=0,
                      rows=[], started_ts=now, finished_ts=0.0, error="")
    threading.Thread(target=_run_scan, daemon=True).start()
    return snapshot()


def _snapshot_locked() -> dict:
    started = _state["started_ts"]
    finished = _state["finished_ts"]
    total = _state["total"]
    elapsed = (finished or time.time()) - started if started else 0
    rows = list(_state["rows"]) if _state["state"] != "running" else []
    return {
        "state": _state["state"],
        "total": total,
        "scanned": _state["scanned"],
        "failed": _state["failed"],
        "progress": round(_state["scanned"] / total * 100, 1) if total else 0,
        "elapsed": round(elapsed, 1),
        "started_at": _fmt_ts(started),
        "finished_at": _fmt_ts(finished),
        "error": _state["error"],
        "rows": rows,
    }


def snapshot() -> dict:
    with _lock:
        return _snapshot_locked()

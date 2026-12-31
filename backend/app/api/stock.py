"""股票行情监控 API

数据源：腾讯行情
  - 实时行情：https://qt.gtimg.cn/q=sh600668,sz399006
  - 关键搜索：https://smartbox.gtimg.cn/s3/?q=杭电&t=all （中文/代码均可）
"""
import re
import time as _time
import requests
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.stock import StockWatch
from ..schemas.common import ok, fail
from ..services import stock_flow, stock_insight, stock_news, stock_screen

router = APIRouter()

QUOTE_URL = "https://qt.gtimg.cn/q={symbols}"
SUGGEST_URL = "https://smartbox.gtimg.cn/s3/"
KLINE_URL = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
REQ_HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"}
SUPPORT_MARKETS = ("sh", "sz", "bj")

# 大盘指数（投资策略页顶部展示）
INDEX_LIST = (
    ("sh", "000001", "上证指数"),
    ("sz", "399001", "深证成指"),
    ("sz", "399006", "创业板指"),
    ("sh", "000688", "科创50"),
    ("sh", "000300", "沪深300"),
)
# 周期 -> 前复权K线字段
PERIOD_FIELDS = {"day": "qfqday", "week": "qfqweek", "month": "qfqmonth"}

# 行情缓存（1 秒 TTL），避免多端轮询时重复外呼上游
_cache = {"ts": 0.0, "key": "", "quotes": {}}
_CACHE_TTL = 1.0
# K线缓存（10 秒 TTL），历史数据无需高频拉取
_kl_cache = {}
_KL_CACHE_TTL = 10.0


def _decode(resp) -> str:
    """腾讯行情返回为 GBK 编码"""
    try:
        return resp.content.decode("gbk", errors="ignore")
    except Exception:  # noqa
        return resp.text


def _num(v):
    try:
        return round(float(v), 3)
    except (TypeError, ValueError):
        return None


def _fmt_quote_time(raw: str) -> str:
    """20261020101113 -> 10:11:13"""
    raw = (raw or "").strip()
    return f"{raw[8:10]}:{raw[10:12]}:{raw[12:14]}" if len(raw) >= 14 else ""


def _parse_quotes(text: str) -> dict:
    """解析行情返回：v_sh600668=\"1~名称~代码~现价~昨收~...~时间~涨跌~涨跌幅~...\""""
    out = {}
    for line in (text or "").split(";"):
        line = line.strip()
        if not line.startswith("v_"):
            continue
        m = re.match(r'v_(\w+)="(.*)"', line)
        if not m:
            continue
        symbol, payload = m.group(1), m.group(2)
        f = payload.split("~")
        if len(f) < 33:
            continue
        out[symbol] = {
            "market": symbol[:2],
            "code": f[2],
            "name": f[1],
            "price": _num(f[3]),
            "prev_close": _num(f[4]),
            "change": _num(f[31]),
            "change_pct": _num(f[32]),
            "time": _fmt_quote_time(f[30]),
        }
    return out


def _unescape_name(s: str) -> str:
    """\\u676d -> 杭"""
    try:
        return s.encode("latin-1").decode("unicode_escape")
    except Exception:  # noqa
        return s


def _parse_suggest(text: str) -> list:
    """解析 s3 返回：v_hint=\"sh~603618~\\u676d\\u7535\\u80a1\\u4efd~hdgf~GP-A^...\""""
    m = re.search(r'"(.*)"', text or "")
    if not m:
        return []
    items = []
    for part in m.group(1).split("^"):
        f = part.split("~")
        if len(f) < 3:
            continue
        market, code, raw_name = f[0].strip(), f[1].strip(), f[2]
        if market not in SUPPORT_MARKETS or not code:
            continue
        items.append({"market": market, "code": code, "name": _unescape_name(raw_name)})
    return items


def _quotes_for(symbols: list) -> dict:
    """批量取行情（带 1 秒缓存）"""
    symbols = sorted({s for s in symbols if s})
    if not symbols:
        return {}
    key = ",".join(symbols)
    now = _time.time()
    if _cache["key"] == key and now - _cache["ts"] < _CACHE_TTL:
        return _cache["quotes"]
    try:
        resp = requests.get(QUOTE_URL.format(symbols=key), headers=REQ_HEADERS, timeout=8)
        quotes = _parse_quotes(_decode(resp))
    except Exception:  # noqa  外部行情不可用时不影响列表展示
        quotes = {}
    _cache.update(ts=now, key=key, quotes=quotes)
    return quotes


@router.get("/indices")
def list_indices():
    """大盘指数实时行情"""
    quotes = _quotes_for([f"{m}{c}" for m, c, _ in INDEX_LIST])
    items = []
    for market, code, name in INDEX_LIST:
        q = quotes.get(f"{market}{code}", {})
        items.append({
            "market": market, "code": code,
            "name": q.get("name") or name,
            "price": q.get("price"),
            "change": q.get("change"),
            "change_pct": q.get("change_pct"),
            "time": q.get("time"),
        })
    return ok({"items": items})


@router.get("/kline")
def get_kline(symbol: str = Query(..., min_length=5),
              period: str = Query("day"),
              limit: int = Query(240, ge=30, le=800)):
    """前复权K线（日/周/月），供策略页绘制蜡烛图与计算技术指标"""
    raw = (symbol or "").strip().lower()
    market, code = raw[:2], raw[2:]
    if market not in SUPPORT_MARKETS or not code.isdigit():
        return fail("股票代码不合法", 400)
    period = period if period in PERIOD_FIELDS else "day"
    key = f"{market}{code}:{period}"
    now = _time.time()
    hit = _kl_cache.get(key)
    if hit and now - hit[0] < _KL_CACHE_TTL:
        return ok(hit[1])
    rows = []
    try:
        resp = requests.get(
            KLINE_URL,
            params={"param": f"{market}{code},{period},,,{limit},qfq"},
            headers=REQ_HEADERS, timeout=8,
        )
        data = (resp.json().get("data") or {}).get(f"{market}{code}") or {}
        rows = data.get(PERIOD_FIELDS[period]) or data.get(period) or []
    except Exception:  # noqa  上游不可用时返回空列表，前端提示暂无数据
        rows = []
    items = []
    for r in rows[-limit:]:
        if len(r) < 6:
            continue
        items.append({
            "date": r[0],
            "open": _num(r[1]), "close": _num(r[2]),
            "high": _num(r[3]), "low": _num(r[4]),
            "volume": _num(r[5]),
        })
    payload = {"symbol": f"{market}{code}", "period": period, "items": items}
    _kl_cache[key] = (now, payload)
    return ok(payload)


@router.get("/news")
def stock_news_list(symbol: str = Query(..., min_length=5),
                    limit: int = Query(30, ge=5, le=60),
                    refresh: bool = Query(False)):
    """个股近期新闻，含当日利好/利空情绪统计（关键词判定，每 2 分钟缓存）"""
    raw = (symbol or "").strip().lower()
    market, code = raw[:2], raw[2:]
    if market not in SUPPORT_MARKETS or not code.isdigit():
        return fail("股票代码不合法", 400)
    return ok(stock_news.snapshot(f"{market}{code}", limit, refresh))


@router.get("/insight")
def stock_insight_list(limit: int = Query(60, ge=20, le=120),
                       period: str = Query("day"),
                       refresh: bool = Query(False)):
    """资讯及政策分析：新闻联播/政策/财经资讯 + 板块与个股影响 + AI 产业链热度"""
    return ok(stock_insight.snapshot(limit, refresh, period))


@router.get("/money-flow")
def money_flow(limit: int = Query(200, ge=20, le=500),
               refresh: bool = Query(False)):
    """主力资金进场榜：按主力净流入排序，含特大单/大单净流入"""
    return ok(stock_flow.snapshot(limit, refresh))


@router.post("/market-scan/start")
def start_market_scan(force: bool = Query(False)):
    """启动全市场选股扫描（沪深A股，剔除创业板），后台执行并返回进度"""
    return ok(stock_screen.start(force))


@router.get("/market-scan/status")
def market_scan_status():
    """查询全市场扫描进度；扫描完成后返回结果行"""
    return ok(stock_screen.snapshot())


@router.get("")
def list_stocks(db: Session = Depends(get_db)):
    """监控列表 + 实时行情"""
    rows = db.query(StockWatch).order_by(StockWatch.sort_order, StockWatch.id).all()
    quotes = _quotes_for([f"{r.market}{r.code}" for r in rows])
    items = []
    for r in rows:
        q = quotes.get(f"{r.market}{r.code}", {})
        items.append({
            "id": r.id, "market": r.market, "code": r.code,
            "name": q.get("name") or r.name,
            "price": q.get("price"),
            "change": q.get("change"),
            "change_pct": q.get("change_pct"),
            "time": q.get("time"),
        })
    return ok({"items": items})


@router.get("/search")
def search_stocks(keyword: str = Query("", min_length=1)):
    """按中文名称或代码搜索（用于添加前查询）"""
    kw = (keyword or "").strip()
    if not kw:
        return ok({"items": []})
    try:
        resp = requests.get(SUGGEST_URL, params={"q": kw, "t": "all"},
                            headers=REQ_HEADERS, timeout=8)
        items = _parse_suggest(_decode(resp))
    except Exception:  # noqa
        items = []
    return ok({"items": items})


@router.post("")
def add_stock(payload: dict, db: Session = Depends(get_db)):
    """添加到监控列表"""
    data = payload or {}
    market = (data.get("market") or "").strip().lower()
    code = (data.get("code") or "").strip()
    name = (data.get("name") or "").strip()
    if market not in SUPPORT_MARKETS or not code:
        return fail("股票代码不合法", 400)
    exist = (db.query(StockWatch)
             .filter(StockWatch.market == market, StockWatch.code == code).first())
    if exist:
        return ok({"id": exist.id}, "该股票已在监控列表中")
    row = StockWatch(market=market, code=code, name=name,
                     sort_order=data.get("sort_order") or 0)
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok({"id": row.id, "market": row.market, "code": row.code, "name": row.name},
              "已添加")


@router.delete("/{sid}")
def delete_stock(sid: int, db: Session = Depends(get_db)):
    row = db.query(StockWatch).filter(StockWatch.id == sid).first()
    if not row:
        return fail("记录不存在", 404)
    db.delete(row)
    db.commit()
    return ok({"deleted": sid}, "已移除")

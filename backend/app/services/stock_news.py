"""个股新闻与利好/利空情绪判定（新浪财经个股资讯）

数据源：https://vip.stock.finance.sina.com.cn/corp/go.php/vCB_AllNewsStock/symbol/{symbol}.phtml
        返回 GBK 编码 HTML，`<div class="datelist">` 内按时间倒序排列「日期 时间 + 标题链接」。

情绪判定：标题关键词加权（强/弱两级），得分 > 0 判利好、< 0 判利空，否则中性。
仅做关键词启发式判定，结果供参考，不构成投资建议。
"""
import html as _html
import re
import threading
import time

import requests

NEWS_URL = "https://vip.stock.finance.sina.com.cn/corp/go.php/vCB_AllNewsStock/symbol/{symbol}.phtml"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://finance.sina.com.cn/",
}

CACHE_TTL = 120          # 单只股票结果缓存（秒）
MAX_CACHE = 200          # 缓存条目上限

# 利好 / 利空关键词（2 分）与弱关键词（1 分）
BULL_STRONG = (
    "涨停", "历史新高", "创新高", "新高", "大涨", "暴涨", "业绩预增", "业绩大增",
    "净利润增长", "净利润大增", "扭亏", "超预期", "中标", "签约", "获批", "增持",
    "回购", "利好", "大幅增长", "提价", "涨价", "分红", "重组成功", "收购",
    "战略合作", "突破", "量产", "投产", "评级上调", "买入评级", "强烈推荐",
    "订单", "净流入", "获批上市", "获准", "扩产", "增资",
)
BULL_WEAK = (
    "上涨", "增长", "回升", "反弹", "改善", "企稳", "走强", "受益", "提振",
    "向好", "积极", "合作", "布局", "发力", "领涨", "跑赢", "看好", "涨",
)
BEAR_STRONG = (
    "跌停", "大跌", "暴跌", "跳水", "新低", "创新低", "减持", "亏损", "业绩下滑",
    "净利润下降", "预亏", "退市", "立案", "调查", "处罚", "罚款", "违规",
    "诉讼", "查封", "冻结", "债务违约", "爆雷", "商誉减值", "计提", "停牌",
    "风险警示", "评级下调", "卖出评级", "利空", "召回", "事故", "停产",
    "裁员", "破产", "清盘", "爆仓", "造假", "失联", "被诉", "强制执行",
)
BEAR_WEAK = (
    "下跌", "回落", "走弱", "承压", "下滑", "减少", "低迷", "谨慎", "警示",
    "暂停", "流失", "风险", "缩水", "乏力", "领跌", "跑输", "降级", "跌",
)

_lock = threading.Lock()
_cache = {}   # symbol -> (ts, payload)

_TAG_RE = re.compile(r"<[^>]+>")
_ITEM_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})&nbsp;(\d{2}:\d{2})&nbsp;&nbsp;"
    r"<a[^>]*href=(?P<q>['\"])(?P<url>.*?)(?P=q)[^>]*>(?P<title>.*?)</a>",
    re.S,
)


def _sentiment(title: str) -> dict:
    text = title or ""
    score = 0
    hits = []
    for kw in BULL_STRONG:
        if kw in text:
            score += 2
            hits.append(kw)
    for kw in BULL_WEAK:
        if kw in text and kw not in hits:
            score += 1
            hits.append(kw)
    for kw in BEAR_STRONG:
        if kw in text:
            score -= 2
            hits.append(kw)
    for kw in BEAR_WEAK:
        if kw in text and kw not in hits:
            score -= 1
            hits.append(kw)
    score = max(-5, min(5, score))
    if score > 0:
        tone = "bull"
    elif score < 0:
        tone = "bear"
    else:
        tone = "neutral"
    return {"sentiment": tone, "score": score, "keywords": hits[:4]}


def _fetch(symbol: str) -> list:
    try:
        resp = requests.get(NEWS_URL.format(symbol=symbol), headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return []
        resp.encoding = "gbk"
        text = resp.text
    except Exception:
        return []
    items = []
    for m in _ITEM_RE.finditer(text):
        date, hm, url, title = m.group(1), m.group(2), m.group("url"), m.group("title")
        title = _html.unescape(_TAG_RE.sub("", title)).strip()
        if not title:
            continue
        item = {"date": date, "time": hm, "title": title, "url": url.strip()}
        item.update(_sentiment(title))
        items.append(item)
    return items


def _summarize(items: list, today: str) -> dict:
    today_items = [i for i in items if i["date"] == today]
    pool = today_items or items
    bull = sum(1 for i in pool if i["sentiment"] == "bull")
    bear = sum(1 for i in pool if i["sentiment"] == "bear")
    neutral = len(pool) - bull - bear
    if bull - bear >= 2:
        tone = "bull"
    elif bear - bull >= 2:
        tone = "bear"
    else:
        tone = "neutral"
    return {
        "today_count": len(today_items),
        "total": len(items),
        "bull": bull, "bear": bear, "neutral": neutral,
        "tone": tone,
        "basis": "today" if today_items else "recent",
    }


def snapshot(symbol: str, limit: int = 30, refresh: bool = False) -> dict:
    """个股近期新闻 + 当日利好/利空统计（120 秒缓存）"""
    symbol = (symbol or "").strip().lower()
    now = time.time()
    with _lock:
        hit = _cache.get(symbol)
        if not refresh and hit and now - hit[0] < CACHE_TTL:
            payload = hit[1]
            return {**payload, "items": payload["items"][:limit], "cached": True}

    items = _fetch(symbol)[:max(limit, 30)]
    today = time.strftime("%Y-%m-%d", time.localtime())
    payload = {
        "symbol": symbol,
        "at": time.strftime("%H:%M:%S", time.localtime()),
        "date": today,
        "summary": _summarize(items, today),
        "items": items,
    }
    if items:
        with _lock:
            if len(_cache) >= MAX_CACHE:
                _cache.clear()
            _cache[symbol] = (time.time(), payload)
    return {**payload, "items": items[:limit], "cached": False}

"""hot_search provider — 百度实时热搜（本地关键词分类，纯 stdlib）。

复刻旧 skills/info/hot_search/scripts/hot_search_engine.py。零宿主 import，
网络走 net.http_get，解析失败返回 []（fail-soft）。
"""

from __future__ import annotations

import ast
import json

from .. import net, pool as pool_mod

# 热搜小分类关键词（纯本地分类，零模型，原样搬入旧表）
HOT_SUB_KW = {
    "时政": ("习近平", "总理", "国务院", "外交部", "峰会", "一带一路", "政府", "两会", "国家主席", "访", "会谈"),
    "财经": ("股价", "基金", "银行", "楼市", "房价", "股市", "涨停", "跌", "币", "经济", "税", "央行", "美联储", "裁员", "收购", "财报"),
    "科技": ("手机", "iPhone", "华为", "小米", "芯片", "AI", "人工智能", "机器人", "电动车", "汽车", "特斯拉", "比亚迪", "发布", "软件", "app"),
    "娱乐": ("明星", "演员", "电影", "综艺", "电视剧", "演唱会", "歌手", "恋情", "离婚", "官宣", "粉丝", "票房", "剧本", "导演"),
    "体育": ("比赛", "夺冠", "决赛", "球员", "教练", "奥运", "世界杯", "比分", "连胜", "足球", "篮球"),
    "社会": ("警方", "调查", "通报", "法院", "交警", "官方", "回应", "救援", "救灾", "事故", "伤人", "遇难", "塌方", "地震"),
}


def classify_hot(title: str) -> str:
    """本地关键词归类热搜小分类。"""
    for sub, kws in HOT_SUB_KW.items():
        for kw in kws:
            if kw.lower() in title.lower():
                return sub
    return "综合"


def _words_from_entry(it):
    words = []
    if not isinstance(it, dict):
        return words
    t = it.get("word")
    if t:
        words.append(t)
    sub = it.get("content")
    if isinstance(sub, list):
        for e in sub:
            words.extend(_words_from_entry(e))
    elif isinstance(sub, str):
        try:
            parsed = ast.literal_eval(sub)
            if isinstance(parsed, list):
                for e in parsed:
                    words.extend(_words_from_entry(e))
        except (ValueError, SyntaxError):
            pass
    return words


def _extract_words(card):
    out = []
    for it in card.get("content", []):
        for w in _words_from_entry(it):
            if w and w not in out:
                out.append(w)
    return out


def fetch(ctx) -> list[dict]:
    """抓百度实时热搜，返回 [{title, sub}]。"""
    cfg = pool_mod.load_config()
    s = (cfg or {}).get("sources", {}).get("baidu_hot", {})
    if not s.get("enabled", True):
        return []
    txt = net.http_get(s.get("url"))
    if not txt:
        return []
    limit = s.get("limit", 6)
    out = []
    try:
        d = json.loads(txt)
        cards = d.get("data", {}).get("cards", [])
        for card in cards[:3]:
            for t in _extract_words(card):
                out.append({"title": t, "sub": classify_hot(t)})
                if len(out) >= limit:
                    break
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


def pool_lines(ctx) -> list[str]:
    return [f"热搜-{it['sub']}|{it['title']}" for it in fetch(ctx)]

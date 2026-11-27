"""ai_hot provider — AI 热点（公开接口，纯 stdlib）。

复刻旧 skills/info/ai_hot/scripts/ai_hot_engine.py。网络走 net.http_get，
兼容 JSON（items/data 数组）与 Markdown（编号列表 `1. [标题](链接)`）两种返回；
空/失败 → []（fail-soft）。
"""

from __future__ import annotations

import json
import re

from .. import net, pool as pool_mod

_MD_ITEM = re.compile(r"^\s*\d+\.\s+\[([^\]]+)\]")


def parse_titles(txt: str, limit: int) -> list[str]:
    """从接口文本提取标题；先按 JSON 解析，失败再按 Markdown 编号列表解析。"""
    try:
        d = json.loads(txt)
    except Exception:
        d = None
    if isinstance(d, dict):
        items = d.get("items") or d.get("data") or []
        out = []
        for it in items[:limit]:
            t = it.get("title") or it.get("text") or ""
            if t:
                out.append(t)
        return out
    out = []
    for line in txt.splitlines():
        m = _MD_ITEM.match(line)
        if m:
            out.append(m.group(1).strip())
            if len(out) >= limit:
                break
    return out


def fetch(ctx) -> list[str]:
    """抓 AI 热点标题列表；空/失败 → []。"""
    cfg = pool_mod.load_config()
    s = (cfg or {}).get("sources", {}).get("aihot", {})
    if not s.get("enabled", True):
        return []
    txt = net.http_get(s.get("url"), timeout=20)
    if not txt:
        return []
    try:
        return parse_titles(txt, s.get("limit", 5))
    except Exception:
        return []


def pool_lines(ctx) -> list[str]:
    return [f"AI|{t}" for t in fetch(ctx)]

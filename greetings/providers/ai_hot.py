"""ai_hot provider — AI 热点（公开接口，纯 stdlib）。

复刻旧 skills/info/ai_hot/scripts/ai_hot_engine.py。网络走 net.http_get，
解析 items/data 数组的 title，空/失败 → []（fail-soft）。
"""

from __future__ import annotations

import json

from .. import net, pool as pool_mod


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
        d = json.loads(txt)
        items = d.get("items") or d.get("data") or []
        out = []
        for it in items[: s.get("limit", 5)]:
            t = it.get("title") or it.get("text") or ""
            if t:
                out.append(t)
        return out
    except Exception:
        return []


def pool_lines(ctx) -> list[str]:
    return [f"AI|{t}" for t in fetch(ctx)]

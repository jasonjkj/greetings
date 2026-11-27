"""history provider — 历史上的今天（公开接口，纯 stdlib）。

复刻旧 skills/info/history/scripts/history_engine.py。网络走 net.http_get，
`code==200` 取 data 列表；失败返回 None / []（fail-soft）。
"""

from __future__ import annotations

import json

from .. import net, pool as pool_mod


def fetch(ctx) -> list[str] | None:
    """抓今天的 historical events 列表；失败返回 None。"""
    cfg = pool_mod.load_config()
    s = (cfg or {}).get("sources", {}).get("history", {})
    if not s.get("enabled", True):
        return None
    txt = net.http_get(s.get("url"), timeout=15)
    if not txt:
        return None
    try:
        data = json.loads(txt)
        if data.get("code") == 200:
            events = data.get("data", [])
            return events if events else None
        return None
    except Exception:
        return None


def pool_lines(ctx) -> list[str]:
    result = fetch(ctx)
    if not result:
        return []
    head = result[:3]
    return [f"历史|{evt}" for evt in head]

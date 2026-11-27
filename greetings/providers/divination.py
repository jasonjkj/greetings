"""divination provider — 抽签（本地签文池，纯 stdlib）。

复刻旧 skills/info/divination/scripts/divination_engine.py 的 roll：
按当日日期做确定性种子，一天一签可复读。签文池外置优先
（GREET_HOME/data/divination-pool.yaml），缺省包内最小样例。
"""

from __future__ import annotations

import random

from . import data_path, load_json_or_yaml


def _load_pool(ctx):
    p = data_path(ctx.home, "divination-pool.yaml", "divination-pool-example.json")
    if p is None:
        return []
    data = load_json_or_yaml(p)
    if not data:
        return []
    signs = []
    for s in data.get("signs_by_level", []):
        signs.append({"level": s.get("level", ""), "tags": s.get("tags", []),
                      "texts": s.get("texts", [])})
    return signs


def _flatten(pool):
    flat = []
    for s in pool:
        for t in s.get("texts", []):
            flat.append({"level": s["level"], "tags": s.get("tags", []), "text": t})
    return flat


def _date_str(ctx) -> str:
    return ctx.now.strftime("%Y-%m-%d")


def _pick_index(rng, size):
    if size <= 0:
        return None
    return rng.randrange(size)


def roll(ctx, category=None, seed=None, avoid=None):
    """抽一签。category 给定时优先该标签下签文；无命中回退全池。

    seed 缺省 → 按当日日期（+category）确定性抽取，一天一签可复读。
    """
    pool = _load_pool(ctx)
    flat = _flatten(pool)
    if not flat:
        return {"ok": False, "error": "empty_pool"}

    if category:
        matched = [f for f in flat if category in f["tags"] or category in f["level"]]
        if matched:
            flat = matched

    effective_seed = seed
    if effective_seed is None:
        effective_seed = _date_str(ctx) + ":" + (category or "")
    rng = random.Random(effective_seed if effective_seed is not False else None)

    if avoid:
        bans = avoid if isinstance(avoid, (list, tuple)) else [avoid]
        filtered = [f for f in flat if f["text"] not in bans]
        if filtered:
            flat = filtered

    idx = _pick_index(rng, len(flat))
    if idx is None:
        return {"ok": False, "error": "empty_pool"}
    pick = flat[idx]
    real_category = pick["tags"][0] if pick["tags"] else None
    return {
        "ok": True,
        "sign": pick["text"],
        "level": pick["level"],
        "category": category or real_category,
        "date": _date_str(ctx),
        "source": "divination",
        "fallback": bool(category) and category not in pick["tags"] and category not in pick["level"],
    }

"""info_pack 原子：9 点信息包（热搜 + AI 原文，附早安结尾）。"""

from __future__ import annotations

from .. import pool, render


def build(ctx) -> dict | None:
    cfg = pool.load_config()
    out = render.build_info_pack(cfg, pool_path=ctx.home / "references" / "pool.txt")
    if not out:
        return None
    tail, _tail_mood = render.compose_ending(ctx.slots)
    if tail:
        out = f"{out}\n\n{tail}"
    return {"title": "信息包", "content": out, "tail": None}
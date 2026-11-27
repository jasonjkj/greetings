"""greeting_pool 原子：池子问候（池子相对 home 定位，非 GREET_HOME 模块级常量）。"""

from __future__ import annotations

from .. import pool, render


def build(ctx) -> dict | None:
    cfg = pool.load_config()
    chosen = pool.pick(
        cfg, now=ctx.now,
        pool_path=ctx.home / "references" / "pool.txt",
        used_path=ctx.home / "cron" / "chitchat-used.json",
        rng=ctx.rng,
    )
    if not chosen:
        return None
    body = render.build_text(chosen)
    return {"title": chosen["big"], "content": body, "tail": None}
"""config.py — 投递时点 / 概率 / 条数的内置默认与逐键合并。

外置 pool-config.json 的 `delivery` / `chances` / `counts` 三段缺键时回落本模块默认，
保证旧配置（缺段）下 `--cron` 照常运行不崩（fail-soft）。
"""

from __future__ import annotations

DEFAULT_DELIVERY = {
    "health_check": {"at": "07:05"},
    "morning": {"at": "08:30"},
    "info_pack": {"hour": 9},
    "greetings": {"hours": [11, 14, 17, 20]},
    "evening_todo": {"at": "22:00"},
    "souljournal": {"at": "22:30"},
}

DEFAULT_CHANCES = {
    "pool_send": 0.5,
    "invite": 0.1,
    "mood_tail": 0.2,
    "poem_tail": 0.2,
    "morning_image": 0.15,
}

DEFAULT_COUNTS = {
    "info_hot": 5,
    "info_ai": 5,
    "souljournal_min": 2,
    "souljournal_max": 3,
    "morning_dedup_days": 3,
}

OWNED_IDS: frozenset[str] = frozenset(
    {
        "greeting_pool",
        "info_pack",
        "souljournal",
        "morning",
        "evening_todo",
        "health_check",
    }
)


def merge(base: dict, over: dict) -> dict:
    """逐键浅合并：`over` 中非 None 的键覆盖 `base`，其余保留 `base` 值。"""
    return {**base, **{k: v for k, v in (over or {}).items() if v is not None}}


def delivery(cfg: dict) -> dict:
    """取投递时点配置，缺键回落 DEFAULT_DELIVERY。"""
    return merge(DEFAULT_DELIVERY, (cfg or {}).get("delivery"))


def chances(cfg: dict) -> dict:
    """取概率配置，缺键回落 DEFAULT_CHANCES。"""
    return merge(DEFAULT_CHANCES, (cfg or {}).get("chances"))


def counts(cfg: dict) -> dict:
    """取条数配置，缺键回落 DEFAULT_COUNTS。"""
    return merge(DEFAULT_COUNTS, (cfg or {}).get("counts"))

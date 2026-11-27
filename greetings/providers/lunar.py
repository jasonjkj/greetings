"""lunar provider — 黄历/农历/星座/节日（本地计算，lunar-python 可选依赖）。

复刻旧 skills/info/lunar/scripts/lunar_engine.py 的 calc_lunar。纯本地零网络；
lunar-python 缺失 → 返回 []（fail-soft，与旧引擎一致）。
"""

from __future__ import annotations

import time
from datetime import datetime

from .. import pool as pool_mod


def _ensure_lunar_python() -> bool:
    try:
        import lunar_python  # noqa: F401

        return True
    except ImportError:
        return False


def fetch(ctx):
    """返回黄历/星座/节日行列表；无 lunar-python 或禁用 → []。"""
    cfg = pool_mod.load_config()
    s = (cfg or {}).get("sources", {}).get("lunar", {})
    if not s.get("enabled", True):
        return []
    if not _ensure_lunar_python():
        return []
    from lunar_python import Solar

    now: datetime = ctx.now
    solar = Solar.fromYmd(now.year, now.month, now.day)
    lunar = solar.getLunar()
    parts = []
    lunar_txt = (f"农历{lunar.getYearInChinese()}{lunar.getYearShengXiao()}年"
                 f"{lunar.getMonthInChinese()}月{lunar.getDayInChinese()}")
    yi = lunar.getDayYi()
    ji = lunar.getDayJi()
    yi_txt = "、".join(yi[:3]) if yi else "诸事不宜"
    ji_txt = "、".join(ji[:3]) if ji else "无"
    gz = lunar.getDayInGanZhi()
    parts.append(f"黄历|{lunar_txt}。宜{yi_txt}，忌{ji_txt}。今日{gz}。")
    xz = solar.getXingZuo()
    parts.append(f"星座|今天是{xz}座月。")
    for ft in solar.getFestivals():
        parts.append(f"节日|今天是{ft}。")
    for ft in lunar.getFestivals():
        parts.append(f"节日|今天是{ft}。")
    return parts


def pool_lines(ctx):
    return fetch(ctx)

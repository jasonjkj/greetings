"""calendar provider — 节日/节气/主题日（本地数据，纯 stdlib）。

复刻旧 skills/info/calendar/scripts/calendar_engine.py + calendar-lookup.py。
数据外置优先（GREET_HOME/data/calendar/...），缺省包内最小样例。
扮演引导行经 ctx.slots.profession_rec(tags, top_n) 注入（缺省空）。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import data_path, load_json_or_yaml


def _theme_data(home):
    p = data_path(home, "calendar/themes/theme_calendar.yaml", None)
    return load_json_or_yaml(p) if p else None


def _holidays_data(home):
    p = data_path(home, "calendar/holidays_china.json", "calendar-example.min.json")
    return load_json_or_yaml(p) if p else {}


def fetch_events(ctx) -> list[str]:
    """返回节日/节气文案列表（复刻旧 fetch_calendar_events）。"""
    now: datetime = ctx.now
    mmdd = now.strftime("%m-%d")
    yyyy_mm_dd = now.date().isoformat()
    events = []
    cal = _theme_data(ctx.home)
    holidays = _holidays_data(ctx.home)

    # 世界节日 / 世界日 / 节气（theme_calendar.yaml，MM-DD 匹配，各取第一条）
    if cal:
        for section in ("world_holidays", "world_days"):
            for h in cal.get(section, []):
                if h.get("date") == mmdd:
                    events.append(f"节日|今天是{h['name']}。")
                    break
        for s in cal.get("solar_terms", []):
            if s.get("date") == mmdd:
                events.append(f"节气|今日{s['name']}。")
                break
    # 中国节假日（holidays_china.json，按完整日期匹配，取第一条）
    for h in holidays.get("holidays", []) + holidays.get("partial_holidays", []):
        if yyyy_mm_dd in h.get("dates", [h.get("date", "")]):
            events.append(f"节日|今天是{h['name']}。")
            break
    return events


def _lookup(ctx):
    """复刻旧 calendar-lookup.lookup()：返回按优先级排的今日事件列表。"""
    now: datetime = ctx.now
    mmdd = now.strftime("%m-%d")
    yyyy_mm_dd = now.date().isoformat()
    results = []
    cal = _theme_data(ctx.home)
    holidays = _holidays_data(ctx.home)
    if not cal:
        return results
    for h in cal.get("world_holidays", []):
        if h.get("date") == mmdd:
            results.append({"type": "world_holiday", "name": h.get("name", ""),
                            "desc": h.get("desc", ""),
                            "profession_tags_boost": h.get("profession_tags_boost", [])})
    for d_entry in cal.get("world_days", []):
        if d_entry.get("date") == mmdd:
            results.append({"type": "world_day", "name": d_entry.get("name", ""),
                            "desc": d_entry.get("desc", ""),
                            "profession_tags_boost": d_entry.get("profession_tags_boost", [])})
    for s in cal.get("solar_terms", []):
        if s.get("date") == mmdd:
            results.append({"type": "solar_term", "name": s.get("name", ""),
                            "desc": s.get("desc", ""), "profession_tags_boost": []})
    for h in holidays.get("holidays", []) + holidays.get("partial_holidays", []):
        if yyyy_mm_dd in h.get("dates", [h.get("date", "")]):
            theme_name = h.get("name", "")
            theme_desc = ""
            theme_boost = []
            for ch in cal.get("chinese_holiday_themes", []):
                if ch.get("holiday_name") == h.get("name"):
                    theme_name = ch.get("name", h.get("name", ""))
                    theme_boost = ch.get("profession_tags_boost", [])
                    theme_desc = ch.get("desc", "")
                    break
            results.append({"type": "chinese_holiday", "name": theme_name,
                            "desc": theme_desc, "profession_tags_boost": theme_boost})
    return results


def today_festival(ctx) -> dict | None:
    """今日节日 {name, desc, tags}；无 → None。优先级：世界节日>世界日>节气>中国节假日。"""
    for ev in _lookup(ctx):
        tags = ev.get("profession_tags_boost") or []
        if tags or ev.get("type") in ("chinese_holiday", "world_holiday", "world_day", "solar_term"):
            return {"name": ev.get("name", ""), "desc": ev.get("desc", ""), "tags": tags}
    return None


def pool_lines(ctx) -> list[str]:
    """池子行：节日/节气行 + 节日行 + 扮演引导行（fail-soft）。"""
    lines = fetch_events(ctx)
    fest = today_festival(ctx)
    if fest:
        name = fest.get("name", "")
        line = f"节日|今日{name}" + (f" · {fest['desc']}" if fest.get("desc") else "")
        lines.append(line)
        try:
            rec = ctx.slots.profession_rec(fest.get("tags") or [], 3)
            if rec:
                lines.append(f"扮演|今天是{name}，要不要来一场扮演？试试【{rec[0]}】")
        except Exception:
            pass
    return lines

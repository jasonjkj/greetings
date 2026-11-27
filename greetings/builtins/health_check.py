"""health_check 原子：问候体检（边沿触发）。

仅当状态从 ok/warn 翻转为 fail（新挂）或从 fail 翻转为 ok/warn（已恢复）时返回报警/恢复文本；
持续挂、全绿、无变化 → None。自身异常 → crash 文案。全程 fail-soft。
"""

from __future__ import annotations

import contextlib
import io
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import state, templates
from ..providers import ai_hot, calendar, hot_search, lunar, weather


STATE_REL = ("data", "health-state.json")


def _state_path(home: Path) -> Path:
    return home.joinpath(*STATE_REL)


def _load_state(home: Path) -> dict:
    path = _state_path(home)
    if not path.exists():
        return {"failures": {}}
    try:
        # state module is JSON-only; read directly
        import json

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"failures": {}}
        if "failures" not in data or not isinstance(data["failures"], dict):
            data["failures"] = {}
        return data
    except Exception:
        return {"failures": {}}


def _save_state(home: Path, data: dict) -> None:
    try:
        state.write_json_atomic(_state_path(home), data)
    except Exception:
        pass


def _probe_sources(ctx) -> list[tuple[str, str, str]]:
    """探测各数据源。返回 (name, status, detail)。status ∈ {"ok","fail","warn"}。"""
    checks: list[tuple[str, str, str]] = []
    # weather
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = weather.fetch(ctx)
        if isinstance(res, dict) and "temp" in res:
            checks.append(("weather", "ok", ""))
        else:
            checks.append(("weather", "fail", "no temp"))
    except Exception:
        checks.append(("weather", "fail", "exception"))
    # hot_search
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = hot_search.fetch(ctx)
        if res:
            checks.append(("热搜", "ok", ""))
        else:
            checks.append(("热搜", "fail", "0 命中"))
    except Exception:
        checks.append(("热搜", "fail", "exception"))
    # ai_hot
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = ai_hot.fetch(ctx)
        if res:
            checks.append(("ai_hot", "ok", ""))
        else:
            checks.append(("ai_hot", "fail", "empty"))
    except Exception:
        checks.append(("ai_hot", "fail", "exception"))
    # lunar
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = lunar.fetch(ctx)
        # lunar.fetch usually returns list/structure; just don't fail
        if res:
            checks.append(("lunar", "ok", ""))
        else:
            checks.append(("lunar", "warn", "empty"))
    except Exception:
        checks.append(("lunar", "fail", "exception"))
    # calendar
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            res = calendar.fetch_events(ctx)
        # expect list or truthy; treat empty as warn/ok per typical, but brief only states probe exists
        if res:
            checks.append(("calendar", "ok", ""))
        else:
            checks.append(("calendar", "warn", "empty"))
    except Exception:
        checks.append(("calendar", "fail", "exception"))
    # pool.txt mtime is today
    try:
        pool_path = Path(ctx.home) / "references" / "pool.txt"
        if pool_path.exists():
            mtime = datetime.fromtimestamp(pool_path.stat().st_mtime)
            if mtime.date() == ctx.now.date():
                checks.append(("pool.txt", "ok", "fresh"))
            else:
                checks.append(("pool.txt", "fail", "stale"))
        else:
            checks.append(("pool.txt", "fail", "missing"))
    except Exception:
        checks.append(("pool.txt", "fail", "exception"))
    return checks


def _probe_crons(ctx) -> list[tuple[str, str, str]]:
    checks: list[tuple[str, str, str]] = []
    try:
        cron_list = ctx.slots.cron_health() or []
    except Exception:
        return checks
    for item in cron_list:
        try:
            name = str(item.get("name", ""))
            status = str(item.get("status", ""))
            detail = str(item.get("detail", ""))
        except Exception:
            continue
        checks.append((f"cron·{name}", status, detail))
    return checks


def _update_and_report(home: Path, checks: list[Any], now: datetime) -> str:
    """纯函数：读旧状态 → 边沿触发 → 写新状态 → 返回文本或 ""。"""
    state = _load_state(home)
    failures = dict(state.get("failures") or {})
    now_str = now.strftime("%Y-%m-%d %H:%M")

    alarms: list[str] = []
    recovered: list[str] = []

    for item in checks:
        try:
            if isinstance(item, tuple) or isinstance(item, list):
                name = str(item[0])
                status = str(item[1])
            else:
                continue  # skip invalid
        except Exception:
            continue
        was_fail = failures.get(name) is not None
        is_fail = status == "fail"
        if is_fail and not was_fail:
            # 新挂
            alarms.append(name)
            failures[name] = now_str
        elif (not is_fail) and was_fail:
            # 已恢复
            recovered.append(name)
            failures.pop(name, None)
        # else: 持续挂 or 持续非挂 → 无变化

    new_state = {"failures": failures}
    _save_state(home, new_state)

    if alarms:
        tpl = templates.load_templates(home)["health_check"]
        fail_header = tpl["fail_header"].format(n=len(alarms))
        rows = []
        for nm in alarms:
            at = failures.get(nm) or now_str
            rows.append(tpl["fail_row"].format(name=nm, at=at))
        return "\n".join([fail_header] + rows)
    if recovered:
        tpl = templates.load_templates(home)["health_check"]
        names = "、".join(recovered)
        return tpl["recovered"].format(names=names)
    return ""


def build(ctx) -> dict | None:
    try:
        try:
            checks = list(_probe_sources(ctx)) + list(_probe_crons(ctx))
        except Exception:
            checks = []
        text = _update_and_report(Path(ctx.home), checks, ctx.now)
        if text:
            return {"title": "体检", "content": text, "tail": None}
        return None
    except Exception as e:
        try:
            tpl = templates.load_templates(Path(ctx.home))["health_check"]
            return {"title": "体检", "content": tpl["crash"].format(err=e), "tail": None}
        except Exception:
            return {"title": "体检", "content": f"问候体检：脚本异常 {e}", "tail": None}

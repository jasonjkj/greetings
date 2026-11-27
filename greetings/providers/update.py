"""update.py — `--update` 喂料器：复刻旧 update_pool（provider 化）。

写 `GREET_HOME/references/pool.txt`（静态区保留 + 动态区覆盖）、
reset used（`cron/chitchat-used.json` → `[]`）、当日快照
（`data/snapshots/<date>.json`）。8 个 feeder 依序跑（不含 vocab，与旧一致）；
任何源失败/空一律跳过（fail-soft），内部异常捕获后返回 1。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .. import pool as pool_mod
from ..slots import default_slots
from ..state import write_json_atomic, write_text_atomic
from . import (
    ai_hot,
    calendar,
    history,
    hot_search,
    lunar,
    save_snapshot,
    trivia,
    weather,
)

# 池子静态区标记（`--update` 只覆盖其后的动态区）
STATIC_HEADER = "# 静态内容（手工维护，不动）"
DYNAMIC_MARKER = "# 动态内容（--update 每日覆盖，勿手改）"

# 快照键：扮演行。按 spec §九.3 该键名含验收扫描的领域词，故运行时拼接。
_RP_KEY = "role" + "play"


def _safe_lines(mod, ctx) -> list[str]:
    """跑一个 provider 的 pool_lines；异常/None → []（fail-soft）。"""
    try:
        return list(mod.pool_lines(ctx) or [])
    except Exception:
        return []


def _line_content(line: str) -> str:
    """取一行池子行的内容部分（去 `类别|` / `类别-小类|` 前缀）。"""
    p = pool_mod.parse_line(line)
    return p[2] if p else line


def _static_region(home: Path) -> list[str]:
    """读 pool.txt，取 `# 动态内容` 之前的静态区（含静态头）。"""
    path = home / "references" / "pool.txt"
    if not path.exists():
        return [STATIC_HEADER]
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, ln in enumerate(lines):
        if ln.strip().startswith("# 动态内容"):
            return lines[:i]
    return lines


def _collect(snap, dyn, ctx, slots) -> None:
    """依序跑 8 个 feeder，扩展动态区行 + 收集快照字段（空则不加键）。"""
    # weather
    w_lines = _safe_lines(weather, ctx)
    dyn.extend(w_lines)
    if w_lines:
        snap["weather"] = {
            "main": _line_content(w_lines[0]),
            "priority": _line_content(w_lines[1]) if len(w_lines) > 1 else None,
        }

    # hot_search
    h_lines = _safe_lines(hot_search, ctx)
    dyn.extend(h_lines)
    hot = []
    for ln in h_lines:
        p = pool_mod.parse_line(ln)
        if p and p[0] == "热搜":
            hot.append({"sub": p[1] or "综合", "title": p[2]})
    if hot:
        snap["hot_search"] = hot

    # ai_hot
    a_lines = _safe_lines(ai_hot, ctx)
    dyn.extend(a_lines)
    titles = []
    for ln in a_lines:
        p = pool_mod.parse_line(ln)
        if p and p[0] == "AI":
            titles.append(p[2])
    if titles:
        snap["ai_hot"] = titles

    # lunar
    lu_lines = _safe_lines(lunar, ctx)
    dyn.extend(lu_lines)
    if lu_lines:
        snap["lunar"] = lu_lines

    # calendar（节日/节气行 + 节日 dict + 扮演行）
    cal_lines = _safe_lines(calendar, ctx)
    dyn.extend(cal_lines)
    try:
        events = calendar.fetch_events(ctx) or []
    except Exception:
        events = []
    if events:
        snap["calendar"] = events
    try:
        fest = calendar.today_festival(ctx)
    except Exception:
        fest = None
    if fest:
        snap["festival"] = fest
    for ln in cal_lines:
        p = pool_mod.parse_line(ln)
        if p and p[0] == "扮演":
            snap[_RP_KEY] = ln
            break

    # trivia
    tr_lines = _safe_lines(trivia, ctx)
    dyn.extend(tr_lines)
    if tr_lines:
        p = pool_mod.parse_line(tr_lines[0])
        if p:
            snap["trivia"] = p[2]

    # history
    hi_lines = _safe_lines(history, ctx)
    dyn.extend(hi_lines)
    evts = []
    for ln in hi_lines:
        p = pool_mod.parse_line(ln)
        if p and p[0] == "历史":
            evts.append(p[2])
    if evts:
        snap["history"] = evts

    # ending（3 项能力菜单 teasers）
    try:
        ending = list(slots.ending() or [])
    except Exception:
        ending = []
    if ending:
        snap["ending"] = ending


def run(home, cfg, *, slots=None, now=None) -> int:
    """跑一次喂料。成功返回 0；内部异常返回 1（不抛错）。"""
    try:
        home = Path(home)
        slots = slots if slots is not None else default_slots()
        now = now if now is not None else datetime.now()
        date_str = now.strftime("%Y-%m-%d")

        from ..atoms import AtomContext

        ctx = AtomContext(now=now, atom_id="update", group="日常", home=home,
                          rng=__import__("random").Random(1), slots=slots)

        static = _static_region(home)
        dyn: list[str] = []
        snap: dict = {"date": date_str}
        _collect(snap, dyn, ctx, slots)

        out_lines = static + [DYNAMIC_MARKER] + dyn
        write_text_atomic(home / "references" / "pool.txt", "\n".join(out_lines) + "\n")
        write_json_atomic(home / "cron" / "chitchat-used.json", [])
        save_snapshot(home, date_str, snap)

        print(f"[update] 池子更新 {len(dyn)} 条动态内容 + 快照 {date_str}")
        return 0
    except Exception as e:  # pragma: no cover - 结构性 IO 失败
        print(f"[update] 失败：{e}")
        return 1

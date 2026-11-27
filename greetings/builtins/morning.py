"""morning 原子：早安出门包（待办 + 天气 + 黄历 + 生图彩蛋）。

复刻旧 morning 脚本可观察行为：待办按 high>medium>low 取最高一条并做去重窗口，
天气/黄历从池子 references/pool.txt 原文保真读取；生图彩蛋命中时整条替换。
首行「开头：」冒号标题 + 空行分块，规避微信短聊拆分。全程 fail-soft。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .. import config, pool, render, templates, todo, state

STATE_REL = ("data", "morning-mentioned.json")
PRIO_ORDER = {"high": 0, "medium": 1, "low": 2}


def _pool_cat(home, big):
    """读池子里指定大类内容列表（去重保序）；缺失/异常 → []。"""
    home_path = Path(home) if not isinstance(home, Path) else home
    path = home_path / "references" / "pool.txt"
    if not path.exists():
        return []
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                parsed = pool.parse_line(line)
                if not parsed:
                    continue
                p_big, _sub, content = parsed
                if p_big == big and content and content not in out:
                    out.append(content)
    except Exception:
        return []
    return out


def _weather(home):
    """池子天气行，` · ` 拼接；无 → None。"""
    lines = _pool_cat(home, "天气")
    if not lines:
        return None
    return " · ".join(lines)


def _lunar(home):
    """池子黄历行 → format_huangli 拍平为单行；无 → None。"""
    lines = _pool_cat(home, "黄历")
    if not lines:
        return None
    try:
        rendered = render.format_huangli(lines[0])
        return " · ".join(x.strip() for x in rendered.splitlines() if x.strip())
    except Exception:
        return lines[0]


def _state_path(home):
    return home.joinpath(*STATE_REL)


def _load_state(home, default_days):
    """读去重状态；损坏/缺失回落默认。"""
    fallback = {"days": default_days, "todo": {}}
    try:
        path = _state_path(home)
        if not path.exists():
            return fallback
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("days", default_days)
        data.setdefault("todo", {})
        return data
    except Exception:
        return fallback


def _mentioned_recently(date_str, now_date, window):
    """date_str（%Y-%m-%d）距今是否在窗口内；无法解析 → False。"""
    if not date_str:
        return False
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception:
        return False
    return (now_date - d).days < window


def _fmt(text, nick):
    """渲染 `{nick}` 占位；异常时退化为字符串替换。"""
    try:
        return text.format(nick=nick)
    except Exception:
        return text.replace("{nick}", nick)


def _compose(opening, closing, blocks):
    """首行冒号标题 + 空行分块；块内多项正文以「 · 」续行拆开。"""
    lines = [f"{opening}："]
    for label, body in blocks:
        body = (body or "").strip()
        body_lines = [ln.strip() for ln in body.split(" · ") if ln.strip()] or [body]
        lines.append("")
        lines.append(f"{label}：{body_lines[0]}")
        lines.extend(body_lines[1:])
    lines.append("")
    lines.append(closing)
    return "\n".join(lines)


def build(ctx) -> dict | None:
    try:
        cfg = getattr(ctx, "cfg", None)
        chances = config.chances(cfg or {})
        counts = config.counts(cfg or {})

        # 生图彩蛋：命中概率且槽位非空 → 整条替换为图片文案
        if ctx.rng.random() < chances["morning_image"]:
            try:
                image = ctx.slots.morning_image()
            except Exception:
                image = None
            if image:
                return {"title": "早安", "content": image, "tail": None}

        tpl = templates.load_templates(ctx.home)
        morning = tpl.get("morning", {})
        greetings = morning.get("greeting") or ["醒了？"]
        closings = morning.get("closing") or [""]
        labels = morning.get("block_labels") or {}
        label_todo = labels.get("todo", "待办")
        label_weather = labels.get("weather", "天气")
        label_lunar = labels.get("lunar", "黄历")

        try:
            nick = ctx.slots.nickname() or ""
        except Exception:
            nick = ""

        now_date = ctx.now.date()
        state_data = _load_state(ctx.home, counts["morning_dedup_days"])
        window = state_data.get("days") or counts["morning_dedup_days"]

        blocks = []

        # 待办块：取优先级最高一条，跳过窗口内已提过的 id
        try:
            todos = list(ctx.slots.todo_items() or [])
        except Exception:
            todos = []
        avail = []
        for item in todos:
            tid = item.get("id")
            if _mentioned_recently(state_data.get("todo", {}).get(tid), now_date, window):
                continue
            content = todo.readable(item.get("text", "") or "")
            if content:
                avail.append((item, content))
        if avail:
            pick, content = sorted(
                avail, key=lambda x: PRIO_ORDER.get(x[0].get("prio"), 3)
            )[0]
            blocks.append((label_todo, content))
            state_data.setdefault("todo", {})[pick.get("id")] = now_date.isoformat()

        # 天气块（原文保真）
        weather = _weather(ctx.home)
        if weather:
            blocks.append((label_weather, weather))

        # 黄历块（format_huangli 拍平）
        lunar = _lunar(ctx.home)
        if lunar:
            blocks.append((label_lunar, lunar))

        opening = _fmt(ctx.rng.choice(list(greetings)), nick)
        closing = _fmt(ctx.rng.choice(list(closings)), nick)
        text = _compose(opening, closing, blocks)

        # 有内容块才落盘（无块＝当天没提任何东西，保持去重记录不变）
        if blocks:
            try:
                state.write_json_atomic(_state_path(ctx.home), state_data)
            except Exception:
                pass

        return {"title": "早安", "content": text, "tail": None}
    except Exception:
        return None

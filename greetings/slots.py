"""slots.py — 宿主注入槽：引擎只认 Slots 的字段，不 import 宿主。

默认实现复刻旧行为本体（心情询问/诗句/能力菜单轮换），host-coupled 能力
统一留空由宿主覆盖（情绪前缀、扮演邀约、LLM 润色/生成、活跃守卫、抽签）。
"""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from . import paths, todo
from .config import DEFAULT_CHANCES
from .state import write_json_atomic

MOOD_TAILS = [
    "\n\n今天心情怎么样？😌",
    "\n\n你今天心情如何？跟我说说~",
    "\n\n今儿个心情还行吗？",
    "\n\n对了，你今天状态怎么样？",
]

POEMS = {
    "春": [
        "春风又绿江南岸，明月何时照我还。",
        "等闲识得东风面，万紫千红总是春。",
        "春眠不觉晓，处处闻啼鸟。",
        "人间四月芳菲尽，山寺桃花始盛开。",
        "沾衣欲湿杏花雨，吹面不寒杨柳风。",
    ],
    "夏": [
        "接天莲叶无穷碧，映日荷花别样红。",
        "稻花香里说丰年，听取蛙声一片。",
        "绿树阴浓夏日长，楼台倒影入池塘。",
        "小荷才露尖尖角，早有蜻蜓立上头。",
        "黄梅时节家家雨，青草池塘处处蛙。",
    ],
    "秋": [
        "自古逢秋悲寂寥，我言秋日胜春朝。",
        "空山新雨后，天气晚来秋。",
        "停车坐爱枫林晚，霜叶红于二月花。",
        "月落乌啼霜满天，江枫渔火对愁眠。",
        "采菊东篱下，悠然见南山。",
    ],
    "冬": [
        "忽如一夜春风来，千树万树梨花开。",
        "孤舟蓑笠翁，独钓寒江雪。",
        "墙角数枝梅，凌寒独自开。",
        "千里黄云白日曛，北风吹雁雪纷纷。",
        "晚来天欲雪，能饮一杯无？",
    ],
}

ENDING_MENU = [
    "查天气", "看热搜", "抽个签", "玩一场扮演",
    "记个笔记", "写句诗", "讲个冷知识", "看看历史上的今天",
]

_EMPTY_PREFIX = lambda: ""  # noqa: E731
_NO_INVITE = lambda: ("", False)  # noqa: E731
_IDENTITY = lambda t: t  # noqa: E731
_NO_GENERATE = lambda msgs: None  # noqa: E731
_SEND = lambda now, atom_id: True  # noqa: E731
_NO_DIVINATION = lambda: None  # noqa: E731
_NO_PROFESSION = lambda tags, top_n: []  # noqa: E731
_NO_TODO = lambda: []  # noqa: E731
_NO_NICKNAME = lambda: ""  # noqa: E731
_DEFAULT_MOOD = lambda: {"mood": "默认", "emoji": ""}  # noqa: E731
_NO_HEALTH = lambda: []  # noqa: E731
_NO_IMAGE = lambda: None  # noqa: E731


@dataclass
class Slots:
    mood_prefix: Callable[[], str] = field(default=_EMPTY_PREFIX)
    mood_tail: Callable[[], str] = field(default=lambda: "")
    poem_tail: Callable[[], str] = field(default=lambda: "")
    ending: Callable[[], list[str]] = field(default=lambda: [])
    scenario_invite: Callable[[], tuple[str, bool]] = field(default=_NO_INVITE)
    llm_polish: Callable[[str], str] = field(default=_IDENTITY)
    llm_generate: Callable[[list[dict]], Optional[str]] = field(default=_NO_GENERATE)
    should_send: Callable[[Any, Optional[str]], bool] = field(default=_SEND)
    divination_roll: Callable[[], Optional[dict]] = field(default=_NO_DIVINATION)
    profession_rec: Callable[[list[str], int], list[str]] = field(default=_NO_PROFESSION)
    todo_items: Callable[[], list[dict]] = field(default=_NO_TODO)
    nickname: Callable[[], str] = field(default=_NO_NICKNAME)
    mood_state: Callable[[], dict] = field(default=_DEFAULT_MOOD)
    cron_health: Callable[[], list] = field(default=_NO_HEALTH)
    morning_image: Callable[[], Optional[str]] = field(default=_NO_IMAGE)


def _cursor_path() -> Path:
    return paths.greet_home() / "data" / "ending-cursor.json"


def _load_cursor():
    try:
        with open(_cursor_path(), encoding="utf-8") as f:
            return json.load(f).get("i", 0)
    except Exception:
        return 0


def _save_cursor(i):
    try:
        p = _cursor_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(p, {"i": i})
        return True
    except Exception:
        return False


def default_slots(rng: Any = None, chances: dict | None = None) -> Slots:
    """组装默认实现；传 rng 可注入随机源（测试定种子专用），chances 覆盖概率。"""
    rng = rng if rng is not None else random
    ch = {**DEFAULT_CHANCES, **(chances or {})}

    def _mood_tail():
        if rng.random() < ch["mood_tail"]:
            return rng.choice(MOOD_TAILS)
        return ""

    def _poem_tail():
        if rng.random() >= ch["poem_tail"]:
            return ""
        month = time.localtime().tm_mon
        if month in (3, 4, 5):
            season = "春"
        elif month in (6, 7, 8):
            season = "夏"
        elif month in (9, 10, 11):
            season = "秋"
        else:
            season = "冬"
        pool = POEMS.get(season, POEMS["春"])
        return "\n\n" + rng.choice(pool)

    def _ending():
        i = _load_cursor()
        teasers = [ENDING_MENU[(i + k) % len(ENDING_MENU)] for k in range(3)]
        _save_cursor((i + 3) % len(ENDING_MENU))
        return teasers

    def _todo_items():
        try:
            return todo.load_todo(paths.greet_home() / "data" / "todo.md")
        except Exception:
            return []

    def _nickname():
        try:
            p = paths.greet_home() / "data" / "profile.json"
            with open(p, encoding="utf-8") as f:
                return json.load(f).get("nickname", "") or ""
        except Exception:
            return ""

    def _mood_state():
        try:
            p = paths.greet_home() / "data" / "mood.json"
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
            return {"mood": "默认", "emoji": ""}
        except Exception:
            return {"mood": "默认", "emoji": ""}

    return Slots(
        mood_prefix=_EMPTY_PREFIX,
        mood_tail=_mood_tail,
        poem_tail=_poem_tail,
        ending=_ending,
        scenario_invite=_NO_INVITE,
        llm_polish=_IDENTITY,
        llm_generate=_NO_GENERATE,
        should_send=_SEND,
        divination_roll=_NO_DIVINATION,
        profession_rec=_NO_PROFESSION,
        todo_items=_todo_items,
        nickname=_nickname,
        mood_state=_mood_state,
        cron_health=_NO_HEALTH,
        morning_image=_NO_IMAGE,
    )
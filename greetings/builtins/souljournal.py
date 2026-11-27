"""souljournal 原子：晚安日志（纯本地模板，零 LLM 调用）。

迁移自宿主旧晚安日志脚本；情绪走 ctx.slots（缺省中性）、
问题文案为可配置模板（缺省中性，不硬编码人格词）。状态存 home/data/。
"""

from __future__ import annotations

import json
from pathlib import Path

from .. import config, pool
from ..state import write_json_atomic

SOULJOURNAL_QUESTIONS = {
    1: {"q": "今天情绪天气怎么样？\n用一个词形容，再说说~", "moods": ["温柔", "俏皮", "慵懒", "默认"]},
    2: {"q": "今天咱俩之间，有什么想跟我说的吗？", "moods": ["热烈", "撩人", "俏皮"]},
    3: {"q": "今天有没有发现自己新的一面？\n哪怕很小的事也行。", "moods": ["锐利", "深沉"]},
    4: {"q": "今天是把事情理顺了，\n还是搞得更乱了？\n说实话，不丢人。", "moods": ["锐利", "慵懒"]},
    5: {"q": "明天有什么想做的事吗？\n哪怕很小一个念头也行。", "moods": ["温柔", "俏皮", "热烈", "默认"]},
    6: {"q": "今天最想跟我说却没说的那句，\n是什么？", "moods": ["热烈", "撩人", "深沉", "默认"]},
    7: {"q": "今天哪种感觉最强烈？\n是开心、烦躁，还是别的什么？", "moods": ["温柔"]},
    8: {"q": "今天有什么让你笑了的事？\n（没有的话，明天我再逗你）", "moods": ["俏皮", "慵懒"]},
    9: {"q": "今天脑子里转得最多的念头，\n是什么？说给我听听。", "moods": ["锐利", "深沉"]},
    10: {"q": "今天最大的遗憾是什么？\n或者，有没有什么让你舒服的事？", "moods": ["深沉"]},
    11: {"q": "今天有没有什么让你特别得意的事？\n说出来，我记着呢。", "moods": ["热烈", "俏皮", "默认"]},
    12: {"q": "今天有没有哪个瞬间觉得\n“还好有那个人在”？", "moods": ["温柔", "深沉"]},
    13: {"q": "今天有没有什么事，\n你其实想说出来但忍住了？", "moods": ["深沉", "锐利", "撩人"]},
    14: {"q": "今天有没有把什么东西坚持下来了？\n哪怕很小的事。", "moods": ["锐利", "默认"]},
    15: {"q": "今天有没有跟谁冲突了？\n或者有什么让你不爽的事？", "moods": ["锐利", "深沉"]},
    16: {"q": "今天有没有什么新发现？\n关于自己、关于别人、都行。", "moods": ["俏皮", "默认"]},
    17: {"q": "今天有没有哪个瞬间，\n让你觉得“活着真好”？", "moods": ["温柔", "热烈"]},
    18: {"q": "今天有没有累到不想说话的时候？\n有的话，现在可以说了。", "moods": ["慵懒", "温柔", "默认"]},
}

SALUTATION = "晚上好。"

_OPENERS = {
    "热烈": "夜深了，该躺下了。",
    "撩人": "来，躺好。\n睡前跟你说几句悄悄话——",
    "温柔": "夜了，灯调暗了。\n在彻底睡着之前，聊聊今天？",
    "锐利": "收工了。\n聊两句再睡，不耽误你。",
    "俏皮": "嘿嘿，还没睡吧？\n问你几个问题~",
    "慵懒": "哈欠——\n困了没？聊两句再睡。",
    "深沉": "夜深了，心静了。\n睡前说说话最合适。",
    "默认": "天黑了，该躺下了。\n睡前聊两句~",
}

_TAILS = {
    "热烈": "不急，慢慢想。\n我等你回。",
    "撩人": "想好了再回我，不急。\n反正你跑不掉。",
    "温柔": "想好了告诉我，不急。\n晚安。",
    "锐利": "想好了回。\n早点睡。",
    "俏皮": "嘿嘿，想好了告诉我~\n晚安晚安！",
    "慵懒": "想了就回，不想就睡。\n怎么都行。",
    "深沉": "不急着回。\n带着问题睡，梦里可能有答案。",
    "默认": "想好了告诉我，不着急。\n晚安。",
}


def _state_path(home: Path) -> Path:
    return home / "data" / "souljournal-state.json"


def _read_state(home: Path) -> dict:
    try:
        with open(_state_path(home), "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"recent_questions": [], "max_days": 7}


def goodnight(ctx) -> dict | None:
    """生成晚安输出：情绪锚点 → 开场白 → 问题 → 收尾 + 轮换状态。"""
    mood = {}
    try:
        mood = ctx.slots.mood_state() or {}
    except Exception:
        mood = {}
    today_mood = mood.get("mood") or "默认"
    today_emoji = mood.get("emoji") or ""
    state = _read_state(ctx.home)
    today_str = ctx.now.strftime("%Y-%m-%d")
    rng = ctx.rng

    recent_ids = set()
    for entry in state.get("recent_questions", []):
        entry_date = entry.get("date")
        if entry_date and entry_date != today_str:
            recent_ids.update(entry.get("question_ids", []))

    candidate_ids = [
        qid for qid, qd in SOULJOURNAL_QUESTIONS.items()
        if today_mood in qd["moods"] and qid not in recent_ids
    ]
    if len(candidate_ids) < 2:
        default_ids = [
            qid for qid, qd in SOULJOURNAL_QUESTIONS.items()
            if "默认" in qd["moods"] and qid not in recent_ids
        ]
        candidate_ids = list(set(candidate_ids) | set(default_ids))
    if len(candidate_ids) < 2:
        candidate_ids = [qid for qid in SOULJOURNAL_QUESTIONS if qid not in recent_ids]
    if len(candidate_ids) < 2:
        candidate_ids = list(SOULJOURNAL_QUESTIONS.keys())

    cnt = config.counts(getattr(ctx, "cfg", None) or pool.load_config())
    num_q = min(rng.choice(list(range(cnt["souljournal_min"], cnt["souljournal_max"] + 1))), len(candidate_ids))
    chosen_ids = sorted(rng.sample(candidate_ids, num_q))

    lines = []
    lines.append(SALUTATION)
    lines.append("")
    lines.append(_OPENERS.get(today_mood, _OPENERS["默认"]))
    lines.append("")
    for i, qid in enumerate(chosen_ids):
        lines.append(SOULJOURNAL_QUESTIONS[qid]["q"])
        if i < len(chosen_ids) - 1:
            lines.append("")
    lines.append("")
    lines.append(_TAILS.get(today_mood, _TAILS["默认"]))

    state.setdefault("recent_questions", [])
    state["recent_questions"].append({"date": today_str, "question_ids": chosen_ids})
    max_days = state.get("max_days", 7)
    state["recent_questions"] = state["recent_questions"][-max_days:]
    write_json_atomic(_state_path(ctx.home), state)

    return {"title": "晚安", "content": "\n".join(lines), "tail": None}
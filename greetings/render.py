"""render.py — 渲染管线：各类别格式化 + 信息包 + 问候结尾。

迁移自宿主旧问候子系统的各类别格式化 / 信息包 / 收尾模板。
文案模板外置化（仓内零领域词）。
"""

from __future__ import annotations

import random
from pathlib import Path

# 交互型问候标记：投递层消费并剥离（宿主网关），引擎只负责追加。
MIRROR_SESSION_MARKER = "[MIRROR_SESSION:1]"

INFO_OPENERS = [
    "早呀，今天的消息我挑了几条给你摆这儿——",
    "起来了没，今天的重点给你列好了：",
    "先别急着忙，这几条今天值得留一眼：",
]

INFO_CLOSERS = [
    "哪条戳到你，跟我说一声，我展开讲讲。",
    "有想展开看的，吱一声就行。",
    "这几条够你刷一阵了，看上哪条我陪你细聊。",
    "挑你感兴趣的看，剩下的当我没说。",
]

# 生图 teaser 注入点：宿主接线时可注册 callable（缺省生图类别原样返回）
_IMAGE_TEASE = None


# ── AI 列表模式（聚合输出）────────────────────────────
def format_ai_list(titles):
    """聚合输出多条（吃瓜腔）。"""
    lines = [f"{i+1}. {t}" for i, t in enumerate(titles)]
    return ("你猜怎么着，AI 圈今儿又热闹了，给你列几条：\n\n"
            + "\n\n".join(lines)
            + "\n\n想看哪条细说，跟我说一声~")


# ── 信息包（09:00 常驻：热搜 TopN + AI TopN，三段式，原文保真）────
def format_info_pack(hot_items, ai_items, opening, closing):
    """拼信息包。hot_items/ai_items 为 (sub, 标题) 元组列表，内容原样呈现。"""
    parts = [opening, ""]
    if hot_items:
        parts.append(f"📰 热搜 Top{len(hot_items)}")
        for i, (sub, t) in enumerate(hot_items, 1):
            tag = f"[{sub}] " if sub and sub != "综合" else ""
            parts.append(f"{i}. {tag}{t}")
    if hot_items and ai_items:
        parts.append("")
    if ai_items:
        parts.append("🤖 AI 热点")
        for i, (_, t) in enumerate(ai_items, 1):
            parts.append(f"{i}. {t}")
    parts.append("")
    parts.append(closing)
    return "\n".join(parts)


# ── 天气 ─────────────────────────────────────────────
def format_weather(content, sub=None):
    # 分行 + 话题收尾
    if "，防晒" in content or "，别" in content:
        parts = content.split("，", 1)
        return "\n\n".join(parts) if len(parts) == 2 and len(parts[0]) < 15 else content
    parts = content.split("，")
    if len(parts) == 2:
        temp_part = parts[0]  # 北京26°C
        desc_part = parts[1]  # 晴
        city_temp = temp_part.replace("北京", "北京，") if temp_part.startswith("北京") else temp_part
        lines = [city_temp, desc_part, ""]
        footer = random.choice([
            "今天天气还行，适合出去走走~",
            "这温度挺好的，不像前几天那么遭罪。",
            "这天气待屋里浪费了，出去透透气。",
            "比昨天强，别抱怨了。",
            "天气不错，心情也该好点才对。",
        ])
        lines.append(footer)
        return "\n\n".join(lines)
    return content


# ── 热搜 ─────────────────────────────────────────────
def format_hot(content, sub=None):
    sub_tag = f"热搜·{sub}" if sub else "热搜"
    footer = random.choice([
        "这事儿你怎么看？",
        "我看了都惊了，你看到没？",
        "你怎么看这事儿？",
        "反正我是不太信。",
        "你刷到这条没？给我说说你的看法。",
    ])
    return f"{sub_tag}\n\n{content}\n\n{footer}"


# ── AI 单条 ──────────────────────────────────────────
def format_ai(content, sub=None):
    return f"AI圈儿的事：{content}"


# ── 黄历/签文 ────────────────────────────────────────
def format_huangli(content, sub=None):
    parts = content.split("。")
    if len(parts) >= 3:
        date_part = parts[0]  # 农历二〇二六马年七月十九
        yi_ji = parts[1]  # 宜祭祀、普渡、捕捉，忌开市、交易、入宅
        gz_part = parts[2]  # 今日丁丑
        if "，忌" in yi_ji:
            yi_part = yi_ji.split("，忌")[0].replace("宜", "宜：")
            ji_part = "忌：" + yi_ji.split("，忌")[1]
        else:
            yi_part = yi_ji.replace("宜", "宜：")
            ji_part = "忌：无"
        lines = [date_part + "。", yi_part + "。", ji_part + "。", ""]
        yi_key = yi_part.replace("宜：", "").split("、")[0] if yi_part else ""
        ji_key = ji_part.replace("忌：", "").split("、")[0] if ji_part else ""
        fortune = random.choice([
            f"抽一支签——\n\n今日宜{yi_key}，忌{ji_key}。\n\n宜行宜止，皆在你心。",
            f"签曰：\n\n宜{yi_key}，忌{ji_key}。\n\n该做什么，你心里有数。",
            f"今日签：\n\n宜{yi_key}，忌{ji_key}。\n\n诸事随缘，别太拧巴。",
            f"——秉烛夜读，今日宜{yi_key}——",
            f"——心有灵犀，今日忌{ji_key}——",
        ])
        lines.append(fortune)
        lines.append("")
        footer = random.choice([
            "你信不信这个？",
            "嗯，这个签还行。",
            "你自己琢磨琢磨。",
            "保重。",
        ])
        lines.append(footer)
        return "\n\n".join(lines)
    return content


# ── 节日 ─────────────────────────────────────────────
def format_festival(content, sub=None):
    footer = random.choice([
        "你记得这个日子吗？我反正记着呢。",
        "今天这个日子，要不要有点仪式感？",
        "日子特殊，人也该特殊对待。",
        "今天好好过，别辜负了这日子。",
    ])
    return f"{content}\n\n{footer}"


# ── 星座 ─────────────────────────────────────────────
def format_zodiac(content, sub=None):
    footer = random.choice([
        "今天运势不错，你信不信？",
        "这种东西信则有不信则无——但我替你看了。",
        "今天的运势还可以，你猜我怎么知道的？",
        "你什么星座来着？我看看今天跟你搭不搭。",
    ])
    return f"{content}\n\n{footer}"


# ── 生图（宿主注入 teaser 生成；缺省原样返回）────────
def format_image(content, sub=None):
    if _IMAGE_TEASE is not None:
        try:
            out = _IMAGE_TEASE()
            if out:
                return out
        except Exception:
            pass
    return content


# ── 冷知识 ───────────────────────────────────────────
def format_trivia(content, sub=None):
    footer = random.choice([
        "涨知识了不？",
        "这个你之前知道吗？",
        "每天一个冷知识，记好了~",
        "怎么样，是不是没想到？",
        "我脑子里装的可不止这些。",
    ])
    return f"每天一个冷知识：{content}\n\n{footer}"


# ── 历史上的今天 ─────────────────────────────────────
def format_history(content, sub=None):
    footer = random.choice([
        "历史上的今天，有意思吧？",
        "历史是个很有意思的东西，你觉得呢？",
        "今天历史上发生了这些事，你知道吗？",
        "历史不会重复，但会押韵。",
        "每天一个历史小知识，记住喽~",
    ])
    return f"历史上的今天：{content}\n\n{footer}"


# ── 注册表：类别 → 格式化函数 ─────────────────────────
FORMATTERS = {
    "天气": format_weather,
    "热搜": format_hot,
    "AI": format_ai,
    "黄历": format_huangli,
    "节日": format_festival,
    "星座": format_zodiac,
    "生图": format_image,
    "冷知识": format_trivia,
    "历史": format_history,
}
# 未注册类别（故事/温柔/盼头/养生等）：默认原样返回，由 build_text 兜底


def build_text(chosen, formatters=None):
    """构建输出文案。AI 列表模式→查 FORMATTERS 注册表→未注册类别原样返回。"""
    big = chosen["big"]
    if chosen.get("_ai_titles"):
        return format_ai_list(chosen["_ai_titles"])
    fmt = (formatters or FORMATTERS).get(big)
    if fmt:
        return fmt(chosen["content"], chosen.get("sub"))
    return chosen["content"]


def utf8_bytes(s: str) -> int:
    return len(s.encode("utf-8"))


def truncate_utf8(s: str, limit: int = 1800) -> str:
    """按 UTF-8 字节截断；截断错误被忽略以避免半个字符。"""
    if utf8_bytes(s) <= limit:
        return s
    return s.encode("utf-8")[:limit].decode("utf-8", errors="ignore")


def collect_fixed(cfg, hot_limit=5, ai_limit=5, pool_path=None):
    """读池子里的热搜/AI 条目，返回 (hot[(sub,标题)], ai[(sub,标题)])，限额截断。"""
    from . import pool
    from .pool import POOL_PATH, parse_line

    hot, ai = [], []
    pp = pool_path if pool_path else POOL_PATH
    if not Path(pp).exists():
        return hot, ai
    with open(pp, encoding="utf-8") as f:
        for ln in f.read().splitlines():
            p = parse_line(ln)
            if not p:
                continue
            big, sub, content = p
            if not content:
                continue
            if big == "热搜" and len(hot) < hot_limit:
                hot.append((sub, content))
            elif big == "AI" and len(ai) < ai_limit:
                ai.append((sub, content))
    return hot, ai


def build_info_pack(cfg, pool_path=None, closing_fn=None, opener=None):
    """信息包：热搜 + AI 原文清单，三段式（开场→信息→收尾）。无数据返回 None。

    closing_fn 缺省用模板轮换收尾（信息保真，不调用方润色原文）。
    """
    pack = cfg.get("info_pack", {})
    if not pack.get("enabled", True):
        return None
    hot, ai = collect_fixed(cfg, pack.get("hot_limit", 5), pack.get("ai_limit", 5), pool_path)
    if not hot and not ai:
        return None
    if closing_fn:
        closing = closing_fn()
    else:
        closing = random.choice(INFO_CLOSERS)
    open_line = opener if opener is not None else random.choice(INFO_OPENERS)
    return format_info_pack(hot, ai, open_line, closing)


def compose_ending(slots) -> tuple[str, bool]:
    """早安结尾：抽签 + 能力轮换 teasers + 心情询问。任一步失败都不炸问候。

    返回 (text, mood_hit)。mood_hit=True 表示结尾含心情询问（交互型）。
    """
    parts = []
    mood_hit = False
    try:
        d = slots.divination_roll()
        if d and d.get("ok") and d.get("sign"):
            parts.append(f"今日一签：{d['sign']}")
    except Exception:
        pass
    try:
        teasers = slots.ending()
        if teasers:
            parts.append("｜".join(teasers))
    except Exception:
        pass
    mt = slots.mood_tail()
    mood_hit = bool(mt)
    parts.append(mt)
    return "\n\n".join(p for p in parts if p), mood_hit
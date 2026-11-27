"""pool.py — 池子 DSL：解析 / 时段 / 去重 / 加权挑选。

迁移自宿主旧问候脚本（机制部分）。纯逻辑：时间、随机源、路径均可注入，
便于测试与跨平台。
"""

from __future__ import annotations

import json
import random
import time
from datetime import datetime
from pathlib import Path

from . import paths
from .state import write_json_atomic

_DEFAULT_CONFIG = Path(__file__).resolve().parent / "data" / "pool-config.json"

# 模块级路径常量（测试可直接 patch；正式运行由 GREET_HOME 决定）
POOL_PATH = paths.pool_path()
USED_JSON = paths.used_path()

# 时段标签（池子兼容旧写法：晚上|故事|正文 → 类别=故事，时段仍看 categories.slots）
_SLOT_LABELS = frozenset({"白天", "晚上", "静默"})


def load_config(cfg_path=None) -> dict:
    """读池子配置：显式路径 > GREET_HOME 外置 > 包内缺省。读取/解析失败返回 {}（fail-soft）。"""
    if cfg_path:
        path = Path(cfg_path)
    else:
        ext = paths.config_path()
        path = ext if ext.exists() else _DEFAULT_CONFIG
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def parse_line(line: str):
    """解析池子行 → (大类型, 小类, 内容)。

    支持：
      类别|内容
      类别-小类|内容
      时段|类别|内容   （时段仅兼容旧格式，选文时段以 categories[类别].slots 为准）
    """
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "|" not in line:
        return None
    parts = line.split("|")
    # 旧三列：晚上|故事|正文
    if len(parts) >= 3 and parts[0] in _SLOT_LABELS:
        big = parts[1].strip()
        content = "|".join(parts[2:]).strip()
        if not big or not content:
            return None
        return big, None, content
    head, content = line.split("|", 1)
    head, content = head.strip(), content.strip()
    if not head or not content:
        return None
    if "-" in head:
        big, sub = head.split("-", 1)
        return big.strip(), sub.strip(), content
    return head, None, content


def current_slot(cfg: dict, now=None) -> str:
    """返回当前时段（白天/晚上/静默）。跨零点时段用 s>e 判定。

    now 接受 datetime 或 time.struct_time（兼容旧测试传 struct_time）。
    """
    if now is None:
        lt = time.localtime()
        hr = lt.tm_hour
    elif isinstance(now, datetime):
        hr = now.hour
    else:
        hr = now.tm_hour
    slots = cfg.get("time_slots", {})
    for name, rng in slots.items():
        s, e = rng["start"], rng["end"]
        if s < e and s <= hr < e:
            return name
        if s > e and (hr >= s or hr < e):
            return name
    return "白天"


def _used_key(p: dict) -> str:
    """去重键：big|sub|content，跨进程稳定（不可用 id()，那是内存地址）。"""
    return f"{p.get('big', '')}|{p.get('sub') or ''}|{p.get('content', '')}"


def _load_used(used_path=None) -> list[str]:
    """读 used；自动清洗旧格式（存过内存地址整数）条目。缺失/损坏返回 []。"""
    path = Path(used_path) if used_path else USED_JSON
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            used = json.load(f)
    except Exception:
        return []
    return [u for u in used if isinstance(u, str)]


def _save_used(used: list[str], used_path=None) -> None:
    """落盘 used；写失败降级跳过（cron 静默链路不得炸）。"""
    try:
        write_json_atomic(Path(used_path) if used_path else USED_JSON, used)
    except OSError:
        pass


def pick(cfg: dict, now=None, pool_path=None, used_path=None, rng=None):
    """读池子 → 按时段过滤 → 加权随机取一条。

    返回 dict（big/sub/content/weight）；AI 类别附 _ai_titles/_ai_keys；
    静默 / 无候选返回 None。used 去重，用尽清空重开。
    """
    slot = current_slot(cfg, now)
    if slot == "静默":
        return None
    cats = cfg.get("categories", {})
    pool_path = Path(pool_path) if pool_path else POOL_PATH
    lines = []
    if pool_path.exists():
        with open(pool_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    parsed = []
    for ln in lines:
        p = parse_line(ln)
        if not p:
            continue
        big, sub, content = p
        if not content:
            continue
        # 未知类别直接跳过，避免默认「全天可发」把错行放进来
        if big not in cats:
            continue
        cat_cfg = cats[big]
        # 常驻四件套（天气/热搜/AI/黄历）走固定时段投递，不进随机池
        if cat_cfg.get("fixed"):
            continue
        allowed = cat_cfg.get("slots", ["白天", "晚上"])
        if slot not in allowed:
            continue
        weight = cat_cfg.get("weight", 1.0)
        parsed.append({"big": big, "sub": sub, "content": content, "weight": weight})
    if not parsed:
        return None
    used = _load_used(used_path)
    avail = [p for p in parsed if _used_key(p) not in used]
    if not avail:
        # 全部用尽：清空 used 落盘，重新开一轮
        used = []
        _save_used(used, used_path)
        avail = parsed
    weights = [p["weight"] for p in avail]
    chooser = rng if rng is not None else random
    chosen = chooser.choices(avail, weights=weights, k=1)[0]
    # AI 类别：选中即聚合池子里所有 AI 行为列表输出
    if chosen["big"] == "AI":
        ai_all = [p for p in parsed if p["big"] == "AI"]
        chosen["_ai_titles"] = [p["content"] for p in ai_all]
        chosen["_ai_keys"] = [_used_key(p) for p in ai_all]
    return chosen

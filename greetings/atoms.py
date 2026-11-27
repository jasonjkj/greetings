"""atoms.py — 原子投递协议：注册表合并、handler 解析、到期查询。

协议字段（§4.1）：id/group/weight/schedule/window/handler/polish/enabled。
handler 契约（§4.3）：接收 AtomContext，返回 {"title","content","tail"} 或 None。
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

BUILTIN_REGISTRY = Path(__file__).resolve().parent / "data" / "registry.builtin.json"


class AtomError(Exception):
    pass


@dataclass
class AtomContext:
    now: datetime
    atom_id: str
    group: str
    home: Path
    rng: random.Random
    slots: Any
    cfg: Optional[dict] = None


def load_registry(*paths: Path) -> list[dict]:
    """合并注册表：缺失文件跳过；同 id 后加载者覆盖。"""
    merged: dict[str, dict] = {}
    for p in paths:
        p = Path(p)
        if not p.exists():
            continue
        with open(p, "r", encoding="utf-8") as f:
            for atom in json.load(f):
                merged[atom["id"]] = atom
    return list(merged.values())


def _load_file(path: Path):
    """从文件路径 import 模块（唯一模块名避免缓存冲突）。"""
    mod_name = f"greetings_ext_{abs(hash(str(path)))}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise AtomError(f"cannot import handler file: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def resolve_handler(ref: str, home: Path) -> Callable:
    """解析 `module:func` 或 `path.py:func`。失败抛 AtomError。"""
    if ":" not in ref:
        raise AtomError(f"bad handler ref: {ref}")
    loc, func = ref.rsplit(":", 1)
    if not loc or not func:
        raise AtomError(f"bad handler ref: {ref}")
    try:
        if loc.endswith(".py"):
            path = Path(loc)
            if not path.is_absolute():
                path = home / path
            mod = _load_file(path)
        else:
            mod = importlib.import_module(loc)
        fn = getattr(mod, func)
    except Exception as e:
        raise AtomError(f"cannot resolve handler {ref}: {e}") from e
    if not callable(fn):
        raise AtomError(f"handler {ref} is not callable")
    return fn


def call_handler(atom: dict, ctx: AtomContext) -> Optional[dict]:
    """解析 + 调用 handler；任何异常/非 dict/None 一律 fail-soft 返回 None。"""
    try:
        fn = resolve_handler(atom.get("handler") or "", ctx.home)
        out = fn(ctx)
    except Exception:
        return None
    if isinstance(out, dict) and out.get("content"):
        return out
    return None


def _hhmm(s: str) -> int:
    h, m = s.split(":", 1)
    return int(h) * 60 + int(m)


def due_atoms(atoms_list: list[dict], now: datetime, group: Optional[str] = None) -> list[dict]:
    """到期原子：enabled + group 交集 + schedule HH:MM 精确 / window [a,b] 含端点（跨零点支持）。"""
    cur = now.hour * 60 + now.minute
    due = []
    for a in atoms_list:
        if not a.get("enabled", True):
            continue
        g = a.get("group") or []
        if isinstance(g, str):
            g = [g]
        if group is not None and group not in g:
            continue
        sched = a.get("schedule")
        if sched is not None:
            if _hhmm(sched) == cur:
                due.append(a)
            continue
        win = a.get("window")
        if win is not None:
            a0, a1 = _hhmm(win[0]), _hhmm(win[1])
            hit = (a0 <= cur <= a1) if a0 <= a1 else (cur >= a0 or cur <= a1)
            if hit:
                due.append(a)
            continue
        # 无 schedule/window 的原子不经 due_atoms 触发
    return due
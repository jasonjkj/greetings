"""旧 todo.md 解析（只读）：优先级 / id / 文本 + readable 闸门。

对齐旧 morning 脚本的可观察行为，纯 stdlib，无宿主耦合。
"""

from __future__ import annotations

import re

PRIO: dict[str, str] = {"🔴": "high", "🟡": "medium", "🟢": "low"}

_SECTION_RE = re.compile(r"##\s*(🔴|🟡|🟢)")
_ITEM_RE = re.compile(r"- \[ \] \[([^\]]+)\]\s+(.+?)\s*\(added:")


def parse_todo(text: str) -> list[dict]:
    """解析 todo.md 文本，返回 [{"prio", "id", "text"}]。

    `## 🔴|🟡|🟢` 切换当前优先级；非优先级 `##` 标题清空当前优先级；
    条目形如 `- [ ] [id] 内容 (added: ...)`。无优先级分区的条目不采集。
    """
    items: list[dict] = []
    current_prio: str | None = None
    for raw in text.split("\n"):
        line = raw.strip()
        if line.startswith("##"):
            sm = _SECTION_RE.search(line)
            current_prio = PRIO.get(sm.group(1)) if sm else None
            continue
        im = _ITEM_RE.match(line)
        if im and current_prio:
            items.append({
                "prio": current_prio,
                "id": im.group(1),
                "text": im.group(2).strip(),
            })
    return items


def load_todo(path) -> list[dict]:
    """读取 todo.md（UTF-8）；缺失/异常 → []。"""
    try:
        with open(path, encoding="utf-8") as fh:
            return parse_todo(fh.read())
    except Exception:
        return []


def readable(text: str) -> str | None:
    """截取可读主文本：去掉「 — 备注」与「（注解）」；不足 6 字返回 None。"""
    out = text.split(" — ")[0].split("（")[0].strip()
    return out if len(out) >= 6 else None

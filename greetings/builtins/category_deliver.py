"""category_deliver 原子 — B 直投挂载点：按类别从当日快照组装一条投递。

注册表行加 `category` 扩展字段（如 "冷知识"）→ 当日快照对应键 →
复用 `render.build_text` 的类别格式化 → 返回 {title, content, tail}。
无快照 / 无该键 / 无内容 → None（fail-soft）。
"""

from __future__ import annotations

from .. import atoms, providers, render
from ..paths import registry_path

# 类别 → 当日快照键
_CATEGORY_KEY = {
    "天气": "weather",
    "热搜": "hot_search",
    "AI": "ai_hot",
    "黄历": "lunar",
    "星座": "lunar",
    "节日": "festival",
    "冷知识": "trivia",
    "历史": "history",
}


def _pick_prefix(raw, prefix):
    """从快照行列表里取 `prefix|...` 行并去前缀；无 → None。"""
    if isinstance(raw, list):
        for ln in raw:
            if isinstance(ln, str) and ln.startswith(prefix + "|"):
                return ln.split("|", 1)[1]
    return None


def _entry(category, raw):
    """快照条目 → build_text 需要的 (content, sub)；无内容 → (None, None)。"""
    if category == "天气":
        if isinstance(raw, dict):
            return raw.get("main"), None
        return str(raw), None
    if category == "热搜":
        if isinstance(raw, list) and raw and isinstance(raw[0], dict):
            return raw[0].get("title"), raw[0].get("sub")
        return None, None
    if category == "黄历":
        return _pick_prefix(raw, "黄历"), None
    if category == "星座":
        return _pick_prefix(raw, "星座"), None
    if category == "节日":
        if isinstance(raw, dict):
            name = raw.get("name", "")
            desc = raw.get("desc", "") or ""
            return f"今天是{name}。" + desc, None
        return str(raw), None
    if category == "冷知识":
        return str(raw), None
    if category == "历史":
        if isinstance(raw, list) and raw:
            return "\n".join(str(x) for x in raw), None
        return None, None
    return None, None


def build(ctx) -> dict | None:
    reg = atoms.load_registry(atoms.BUILTIN_REGISTRY, registry_path())
    row = next((a for a in reg if a.get("id") == ctx.atom_id), None)
    if not row:
        return None
    category = row.get("category")
    key = _CATEGORY_KEY.get(category)
    if not key:
        return None
    snap = providers.load_snapshot(ctx.home, ctx.now.date().isoformat())
    raw = snap.get(key)
    if not raw:
        return None
    if category == "AI":
        titles = [str(t) for t in raw] if isinstance(raw, list) else []
        if not titles:
            return None
        body = render.build_text({"big": "AI", "content": "", "_ai_titles": titles})
        return {"title": category, "content": body, "tail": None}
    content, sub = _entry(category, raw)
    if not content:
        return None
    body = render.build_text({"big": category, "content": content, "sub": sub})
    return {"title": category, "content": body, "tail": None}

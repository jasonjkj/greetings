"""evening_todo 原子：睡前对账（列出未完成待办，无则静默）。"""

from __future__ import annotations

from .. import templates


def _tpl(ctx) -> dict:
    return templates.load_templates(ctx.home)


def build(ctx) -> dict | None:
    try:
        todos = list(ctx.slots.todo_items() or [])
        if not todos:
            return None
        header = _tpl(ctx)["evening_todo"]["header"].format(n=len(todos))
        rows = "".join(f"・{t.get('text', '')}\n" for t in todos).rstrip("\n")
        return {"title": "睡前待办", "content": f"{header}\n{rows}", "tail": None}
    except Exception:
        return None

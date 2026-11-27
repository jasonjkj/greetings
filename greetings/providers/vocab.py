"""vocab provider — 每日单词（vocab.md 词表 + 复习次数写回，纯 stdlib）。

复刻旧 skills/info/vocab/scripts/vocab_engine.py。词表外置优先
（GREET_HOME/data/vocab.md），无内置缺省；无词表 → 空返回（fail-soft）。
写回 review_count+1 用原子写，防半截覆盖。
"""

from __future__ import annotations

import re

from ..state import write_text_atomic
from . import data_path


def _g(cells, idx):
    return cells[idx] if idx < len(cells) else ""


def parse_vocab(path):
    """解析 vocab.md，返回 (words, lines, col_count)。words 为空 → 空列表。"""
    words = []
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    header_idx = None
    sep_idx = None
    col_count = 0

    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("| 单词"):
            header_idx = i
            cols = [c.strip() for c in s.split("|")]
            col_count = len(cols) - 2
        if header_idx is not None and i == header_idx + 1 and s.startswith("|---"):
            sep_idx = i
            break

    if header_idx is None:
        return words, lines, col_count

    data_start = sep_idx + 1 if sep_idx else header_idx + 2

    for line in lines[data_start:]:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.split("|")]
        if len(cells) < col_count + 2:
            continue

        col1 = cells[1]
        m = re.search(r"\*\*(.+?)\*\*\s*(/.+?/)?", col1)
        if not m:
            continue

        entry = {
            "word": m.group(1).strip(),
            "ipa": m.group(2) or "",
            "meaning": _g(cells, 2),
            "etymology": _g(cells, 3),
            "etymology_chain": _g(cells, 4) if col_count >= 12 else "",
            "cognates": _g(cells, 5) if col_count >= 12 else "",
            "confusables": _g(cells, 6) if col_count >= 12 else "",
            "collocations": _g(cells, 7) if col_count >= 12 else "",
            "example": _g(cells, 8) if col_count >= 12 else _g(cells, 5),
            "mnemonic": _g(cells, 9) if col_count >= 12 else "",
            "add_date": _g(cells, 10) if col_count >= 12 else _g(cells, 6),
            "line_idx": lines.index(line),
        }
        rc_str = _g(cells, 11) if col_count >= 12 else _g(cells, 7)
        m2 = re.search(r"\d+", rc_str)
        entry["review_count"] = int(m2.group()) if m2 else 0
        words.append(entry)
    return words, lines, col_count


def select_entry(words):
    """选词：复习次数最少 -> 添加日期最早。words 为空返回 None。"""
    if not words:
        return None
    words.sort(key=lambda w: (w["review_count"], w["add_date"]))
    return words[0]


def _fmt_etymology_hook(raw):
    if not raw:
        return ""
    hook = raw.split("→")[0].strip()
    if len(hook) < 4:
        hook = raw
    return hook


def _split_example(ex):
    if not ex:
        return "", ""
    m = re.match(r"(.+?[.?!])\s*(.*)", ex)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return ex, ""


def format_entry(w):
    """把选中的词格式化输出为单词卡文本。"""
    out = []
    out.append(f"**● {w['word']}** {w['ipa']}")
    out.append("")
    if w["meaning"]:
        out.append("**释义：**")
        out.append(w["meaning"])
        out.append("")
    hook = _fmt_etymology_hook(w["etymology"])
    if hook:
        out.append("**一句话戳中：**")
        out.append(hook)
        out.append("")
    et_chain = w["etymology_chain"] or w["etymology"]
    if et_chain:
        out.append("**词源链：**")
        out.append(et_chain)
        out.append("")
    if w["cognates"]:
        out.append("**同源词家族（绑一起记）：**")
        out.append(w["cognates"])
        out.append("")
    if w["confusables"]:
        out.append("**易混词对比：**")
        for item in w["confusables"].split("，"):
            item = item.strip()
            if item:
                out.append(f"- {item}")
        out.append("")
    if w["collocations"]:
        out.append("**高频搭配（AML场景）：**")
        for item in w["collocations"].split("，"):
            item = item.strip()
            if item:
                out.append(f"- {item}")
        out.append("")
    if w["example"]:
        out.append("**画面感例句：**")
        en, cn = _split_example(w["example"])
        if en:
            out.append(f"> *\"{en}\"*")
        if cn:
            out.append(f"> （{cn}）")
        out.append("")
    if w["mnemonic"]:
        out.append("**记忆钩子：**")
        out.append(w["mnemonic"])
        out.append("")
    out.append(f"复习次数：{w['review_count'] + 1} ｜ 添加日期：{w['add_date']}")
    return "\n".join(out)


def _update_vocab(path, lines, entry, col_count):
    """review_count+1，最后复习 = 今天（原子写）。"""
    line_idx = entry["line_idx"]
    line = lines[line_idx]
    cells = [c.strip() for c in line.split("|")]

    rc_idx = 11 if col_count >= 12 else 7
    lr_idx = 12 if col_count >= 12 else 8

    cells[rc_idx] = str(entry["review_count"] + 1)
    from datetime import date

    cells[lr_idx] = date.today().isoformat()

    lines[line_idx] = "|" + "|".join(cells[1:-1]) + "|\n"
    write_text_atomic(path, "".join(lines))


def pick(ctx, *, dry_run=False) -> dict:
    """选词 + 更新 + 格式化。返回契约 dict；无词表/失败 → {ok:False, empty:True}。"""
    path = data_path(ctx.home, "vocab.md", None)
    if path is None or not path.exists():
        return {"ok": False, "empty": True, "error": "vocab_not_found", "source": "vocab"}
    try:
        words, lines, col_count = parse_vocab(path)
    except Exception:
        return {"ok": False, "empty": True, "source": "vocab"}
    if not words:
        return {"ok": False, "empty": True, "source": "vocab"}

    w = select_entry(words)
    text = format_entry(w)

    if not dry_run:
        _update_vocab(path, lines, w, col_count)

    return {
        "ok": True,
        "word": w["word"],
        "ipa": w["ipa"],
        "text": text,
        "review_count": w["review_count"] + 1,
        "add_date": w["add_date"],
        "source": "vocab",
        "empty": False,
    }


def pool_lines(ctx) -> list[str]:
    r = pick(ctx)
    if not r.get("ok") or not r.get("text"):
        return []
    return [f"单词|{r['text']}"]

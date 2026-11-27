"""最小 YAML 子集解析（纯 stdlib，零第三方依赖）。

只支持本仓数据文件用到的结构：
- 顶层 map / 嵌套 map（缩进 2 空格）
- 列表项（`- ` 开头），项为标量或 map
- 流内列表 `[a, b, c]`（标量逗号分隔）
- 标量：字符串（可带引号）、整数、浮点、布尔、null
- 注释 `#`（整行或行尾，行内注释仅在前面有空白时生效）

不支持：锚点/别名、多行块、复杂嵌套 flow 结构、tab 缩进。
任何解析失败 → 返回 {}（fail-soft，调用方按空数据处理）。
"""

from __future__ import annotations

_SCALAR_NULL = {"null", "~", ""}
_SCALAR_TRUE = {"true", "True", "TRUE"}
_SCALAR_FALSE = {"false", "False", "FALSE"}


def _strip_comment(line: str) -> str:
    """去掉 ` # ...` 行内注释（# 前必须有空白才视为注释）。"""
    out = []
    in_s = None  # 单引号
    in_d = None  # 双引号
    for ch in line:
        if in_d:
            if ch == '"':
                in_d = None
            out.append(ch)
        elif in_s:
            if ch == "'":
                in_s = None
            out.append(ch)
        elif ch == '"':
            in_d = ch
            out.append(ch)
        elif ch == "'":
            in_s = ch
            out.append(ch)
        elif ch == "#" and (not out or out[-1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _split_kv(s: str):
    """拆 `key: value` → (key, value)。value 可含冒号（URL 等）。"""
    for i, ch in enumerate(s):
        if ch == ":":
            return s[:i].strip(), s[i + 1 :].strip()
    return s, None


def _parse_scalar(s: str):
    s = s.strip()
    if s in _SCALAR_NULL:
        return None
    if s in _SCALAR_TRUE:
        return True
    if s in _SCALAR_FALSE:
        return False
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        parts = _split_flow(inner)
        return [_parse_scalar(p) for p in parts]
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _split_flow(inner: str) -> list[str]:
    """按顶层逗号切分 flow 列表内容（不切引号内逗号）。"""
    parts = []
    cur = []
    in_s = in_d = False
    for ch in inner:
        if in_d:
            cur.append(ch)
            if ch == '"':
                in_d = False
        elif in_s:
            cur.append(ch)
            if ch == "'":
                in_s = False
        elif ch == '"':
            in_d = True
            cur.append(ch)
        elif ch == "'":
            in_s = True
            cur.append(ch)
        elif ch == ",":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur or parts:
        parts.append("".join(cur))
    return [p.strip() for p in parts]


def loads(text: str) -> dict:
    """解析 YAML 文本 → dict。解析失败/非 map → {}。"""
    try:
        lines = []
        for raw in text.splitlines():
            line = _strip_comment(raw)
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip(" "))
            lines.append((indent, line.strip()))
        if not lines:
            return {}
        val, _ = _parse_block(lines, 0, 0)
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def _parse_block(lines, idx, indent):
    """解析从 idx 开始、缩进为 indent 的一个块（map 或 list），返回 (value, next_idx)。"""
    if idx >= len(lines):
        return {}, idx
    cur_indent, content = lines[idx]
    if content.startswith("- "):
        return _parse_list(lines, idx, cur_indent)
    return _parse_map(lines, idx, cur_indent)


def _parse_map(lines, idx, indent):
    obj = {}
    i = idx
    while i < len(lines):
        ind, content = lines[i]
        if ind < indent:
            break
        if ind != indent or content.startswith("- "):
            break
        key, val = _split_kv(content)
        if val is None:
            # 值为空 → 子块
            if i + 1 < len(lines) and lines[i + 1][0] > ind:
                val, i = _parse_block(lines, i + 1, lines[i + 1][0])
            else:
                val, i = None, i + 1
        else:
            val, i = _parse_scalar(val), i + 1
        obj[key] = val
    return obj, i


def _parse_list(lines, idx, indent):
    arr = []
    i = idx
    while i < len(lines):
        ind, content = lines[i]
        if ind < indent:
            break
        if ind != indent or not content.startswith("- "):
            break
        item = content[2:].strip()
        if ":" in item:
            # map 项：`- key: value` 或 `- key:`（值在子块）
            key, val = _split_kv(item)
            entry = {}
            if val is None:
                if i + 1 < len(lines) and lines[i + 1][0] > ind:
                    val, i = _parse_block(lines, i + 1, lines[i + 1][0])
                else:
                    val, i = None, i + 1
            else:
                val, i = _parse_scalar(val), i + 1
            entry[key] = val
            # 继续收该项剩余 key（同一缩进 level，非 `- `）
            while i < len(lines):
                nind, ncontent = lines[i]
                if nind != ind:
                    break
                if ncontent.startswith("- "):
                    break
                nkey, nval = _split_kv(ncontent)
                if nval is None:
                    if i + 1 < len(lines) and lines[i + 1][0] > nind:
                        nval, i = _parse_block(lines, i + 1, lines[i + 1][0])
                    else:
                        nval, i = None, i + 1
                else:
                    nval, i = _parse_scalar(nval), i + 1
                entry[nkey] = nval
            arr.append(entry)
        else:
            arr.append(_parse_scalar(item))
            i += 1
    return arr, i

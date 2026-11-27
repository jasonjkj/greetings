"""trivia provider — 英文冷知识 + 翻译成中文（公开接口，纯 stdlib）。

复刻旧 skills/info/trivia/scripts/trivia_engine.py。网络走 net.http_get；
翻译失败回退英文原文；失败返回 None / []（fail-soft）。
"""

from __future__ import annotations

import json
import urllib.parse

from .. import net, pool as pool_mod


def fetch(ctx) -> str | None:
    """抓一条英文冷知识并翻译成中文；失败 None；翻译失败回退英文原文。"""
    cfg = pool_mod.load_config()
    s = (cfg or {}).get("sources", {}).get("trivia", {})
    if not s.get("enabled", True):
        return None
    fact = _fetch_fact(s)
    if not fact:
        return None
    cn = _translate(s, fact)
    return cn if cn else fact


def _fetch_fact(s) -> str | None:
    txt = net.http_get(s.get("fact_url"), timeout=15)
    if not txt:
        return None
    try:
        data = json.loads(txt)
        return data.get("text", "").strip() or None
    except Exception:
        return None


def _translate(s, text: str) -> str | None:
    q = urllib.parse.quote(text)
    url = f"{s.get('trans_url')}?q={q}&langpair=en%7Czh-CN"
    txt = net.http_get(url, timeout=15)
    if not txt:
        return None
    try:
        data = json.loads(txt)
        translated = data.get("responseData", {}).get("translatedText", "")
        return translated.strip() or None
    except Exception:
        return None


def pool_lines(ctx) -> list[str]:
    t = fetch(ctx)
    if not t:
        return []
    return [f"冷知识|{t}"]

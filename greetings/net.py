"""net.py — 原子共享 HTTP GET（stdlib，零宿主 import）。

对齐旧宿主 tools/http_utils 的职责：GET 返回文本，失败/超时/非 200
一律 None（fail-soft）。纯 urllib，无任何第三方依赖。
"""

from __future__ import annotations

import time
import urllib.request

_DEFAULT_UA = "greetings/0.1 (+https://github.com/jasonjkj/greetings)"


def http_get(url: str, timeout: int = 15, *, retries: int = 1, encoding: str = "utf-8") -> str | None:
    """GET 一个 URL，返回解码后的文本；任何失败/超时/非 200 返回 None。

    retries>1 时每次失败 sleep(1) 后重试。
    """
    for attempt in range(max(1, retries)):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _DEFAULT_UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    return None
                return resp.read().decode(encoding, errors="replace")
        except Exception:
            if attempt + 1 < max(1, retries):
                time.sleep(1)
                continue
            return None
    return None

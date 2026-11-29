"""net.py — 原子共享 HTTP GET（stdlib，零宿主 import）。

对齐旧宿主 tools/http_utils 的职责：GET 返回文本，失败/超时/非 200
一律 None（fail-soft）。纯 urllib，无任何第三方依赖。
"""

from __future__ import annotations

import gzip
import time
import urllib.request

_DEFAULT_UA = "greetings/0.1 (+https://github.com/jasonjkj/greetings)"
_HEADERS = {"User-Agent": _DEFAULT_UA, "Accept-Encoding": "gzip"}


def http_get(url: str, timeout: int = 15, *, retries: int = 1, encoding: str = "utf-8") -> str | None:
    """GET 一个 URL，返回解码后的文本；任何失败/超时/非 200 返回 None。

    请求声明 `Accept-Encoding: gzip` 并解压响应（部分上游如 AIHOT 只发压缩内容，
    不带该头会直接 406）。retries>1 时每次失败 sleep(1) 后重试。
    """
    for attempt in range(max(1, retries)):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) != 200:
                    return None
                raw = resp.read()
                headers = getattr(resp, "headers", None) or {}
                if "gzip" in (headers.get("Content-Encoding") or "").lower():
                    raw = gzip.decompress(raw)
                return raw.decode(encoding, errors="replace")
        except Exception:
            if attempt + 1 < max(1, retries):
                time.sleep(1)
                continue
            return None
    return None

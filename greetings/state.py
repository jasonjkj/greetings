"""state.py — 原子写入（tmp 同目录 + os.replace，防 cron 中断留半截文件）。

os.replace 不跨文件系统，故临时文件必须与目标同目录。
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def _atomic_write_bytes(path, data: bytes) -> None:
    path = os.fspath(path)
    dirname = os.path.dirname(os.path.abspath(path))
    os.makedirs(dirname, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp-atomic-", dir=dirname)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            mode = os.stat(path).st_mode & 0o777
        except FileNotFoundError:
            mode = 0o644
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def write_json_atomic(path, data, indent: int = 2) -> None:
    """原子写 JSON（ensure_ascii=False）。"""
    text = json.dumps(data, ensure_ascii=False, indent=indent)
    _atomic_write_bytes(path, text.encode("utf-8"))


def write_text_atomic(path, text: str) -> None:
    """原子写纯文本 / Markdown。"""
    _atomic_write_bytes(path, text.encode("utf-8"))

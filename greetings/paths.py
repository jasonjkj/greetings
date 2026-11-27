"""paths.py — GREET_HOME 路径解析（跨平台，宿主数据目录由环境变量注入）。

宿主接线：把 GREET_HOME 指向宿主数据目录即可复用同一套引擎。
未设置时缺省 `~/.greetings`（自洽可跑，不建目录）。
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_HOME = "GREET_HOME"


def greet_home() -> Path:
    """引擎数据根目录：读 GREET_HOME 环境变量，缺省 `~/.greetings`。"""
    raw = os.environ.get(ENV_HOME)
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".greetings"


def pool_path() -> Path:
    return greet_home() / "references" / "pool.txt"


def config_path() -> Path:
    return greet_home() / "references" / "pool-config.json"


def used_path() -> Path:
    return greet_home() / "cron" / "chitchat-used.json"


def registry_path() -> Path:
    return greet_home() / "registry.json"


def ensure_parent(path: Path) -> None:
    """确保 path 的父目录存在。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)

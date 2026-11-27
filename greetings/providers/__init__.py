"""providers — 内置内容 provider（fetch/pool_lines 双出口，纯 stdlib）。

每个 provider 服务 `--update`（喂料）与直投两条链路：
- fetch(ctx)    → 结构化数据（对齐旧引擎函数）
- pool_lines(ctx) → 「类别|内容」池子行（复刻旧 update_pool 行拼装）

数据规则：外置优先（GREET_HOME/data/...），缺省兜底（包内 data/...），
都无 → 空返回（fail-soft）。网络类走 net.http_get，零宿主 import。
"""

from __future__ import annotations

import json
from pathlib import Path

from .. import paths

# 包内缺省数据根目录（greetings/data/）
_DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"


def data_path(home, name: str, default: str | None = None) -> Path | None:
    """外置优先、缺省兜底：GREET_HOME/data/<name> 存在用之，否则包内 data/<default>。

    两者都无 → None。default=None 表示无内置缺省（仅外置）。
    """
    ext = Path(home) / "data" / name
    if ext.exists():
        return ext
    if default:
        dft = _DEFAULT_DATA / default
        if dft.exists():
            return dft
    return None


def load_json_or_yaml(path: Path):
    """按扩展名加载 JSON 或最小 YAML 子集；解析失败返回 None（fail-soft）。"""
    if path is None:
        return None
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    if path.suffix.lower() in (".json",):
        try:
            return json.loads(text)
        except Exception:
            return None
    try:
        from . import _yaml

        return _yaml.loads(text)
    except Exception:
        return None


def snapshot_dir(home) -> Path:
    """每日快照目录 GREET_HOME/data/snapshots/。"""
    return Path(home) / "data" / "snapshots"


def load_snapshot(home, date_str: str) -> dict:
    """读当日快照 GREET_HOME/data/snapshots/<date>.json；缺失/损坏返回 {}。"""
    p = snapshot_dir(home) / f"{date_str}.json"
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_snapshot(home, date_str: str, snap: dict) -> None:
    """原子写当日快照；失败静默（fail-soft）。"""
    try:
        from ..state import write_json_atomic

        write_json_atomic(snapshot_dir(home) / f"{date_str}.json", snap)
    except Exception:
        pass


def pool_config():
    """读池子配置（包内 data/pool-config.json）。"""
    from .. import pool

    return pool.load_config()

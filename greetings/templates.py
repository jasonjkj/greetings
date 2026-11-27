"""templates.py — 文案外置：中性默认 + 深合并覆盖。

三个原子的文案模板集中在此，包内给中性默认；宿主可在
`GREET_HOME/data/templates.json` 外置覆盖，或经 `overrides` 参数注入。
缺键 / 解析失败一律保留默认（fail-soft，绝不抛异常）。
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

# 包内中性默认（仓内零领域词）
DEFAULTS = {
    "morning": {
        "greeting": ["醒了？", "早啊，{nick}。", "起了没？"],
        "closing": ["早饭吃了没，别空腹刷手机。", "今天也别太累。"],
        "block_labels": {"todo": "待办", "weather": "天气", "lunar": "黄历"},
    },
    "evening_todo": {"header": "睡前对账：还有 {n} 条待办没着落——"},
    "health_check": {
        "fail_header": "问候体检（{n} 处异常）：",
        "fail_row": "・{name}：挂了（{at} 起）",
        "recovered": "问候体检：{names} 已恢复",
        "crash": "问候体检：脚本异常 {err}",
    },
}


def deep_merge(base: dict, over: dict) -> dict:
    """递归合并两个 dict：同为 dict 的键继续下钻，非 dict 覆盖左值。"""
    result = deepcopy(base)
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def load_templates(home, overrides: dict | None = None) -> dict:
    """起点 DEFAULTS → 深合并外置文件 → 深合并 overrides。fail-soft。"""
    result = deepcopy(DEFAULTS)
    try:
        path = Path(home) / "data" / "templates.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                result = deep_merge(result, json.load(f))
    except Exception:
        pass
    if overrides:
        result = deep_merge(result, overrides)
    return result

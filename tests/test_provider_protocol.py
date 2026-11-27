"""tests/test_provider_protocol.py — provider / 原子协议守卫。

锁定对外契约（README §API/Provider 接口 与 §原子协议）：
- provider 双出口：`fetch(ctx)`（结构化）+ `pool_lines(ctx)`（`类别[-小类]|内容` 行）；
  例外按实现记：calendar = `fetch_events`/`today_festival`，divination = `roll`，
  vocab = `pick`（三者仍各有 `pool_lines`，vocab 除外可单独直投）。
- 池子行可被 `pool.parse_line` 反向解析，`big`/`content` 非空。
- 内置注册表 schema（id/group/handler 必需 + schedule|window 至少其一）全部可解析。
- handler 契约 `build(ctx) -> {title, content, tail} | None`；无内容 → None（fail-soft）。

确定性 / 离线：网络类 provider 全程打桩 `net.http_get`，绝不打真实网络。
"""

from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path

from greetings import atoms, config, net, pool
from greetings.providers import (
    ai_hot,
    calendar,
    divination,
    history,
    hot_search,
    lunar,
    trivia,
    vocab,
    weather,
)

# `--update` 依序喂料的 provider（不含 vocab，与旧喂料器一致）。
FEEDER_MODULES = [weather, hot_search, ai_hot, lunar, calendar, trivia, history]
# 双出口 provider（fetch + pool_lines）。
DUAL_EXIT_MODULES = [weather, hot_search, ai_hot, lunar, trivia, history]

REQUIRED_ATOM_KEYS = {"id", "group", "handler"}


def _ctx(home, **kw) -> atoms.AtomContext:
    kw.setdefault("now", datetime(2026, 10, 13, 9, 0))
    kw.setdefault("home", home)
    kw.setdefault("atom_id", "x")
    kw.setdefault("group", "日常")
    kw.setdefault("rng", random.Random(1))
    from greetings.slots import default_slots

    kw.setdefault("slots", default_slots())
    return atoms.AtomContext(**kw)


def _stub_net(payloads: dict):
    def _get(url, *a, **k):
        for key, txt in payloads.items():
            if key in (url or ""):
                return txt
        return None

    return _get


# ── provider 双出口 ────────────────────────────────────────────


def test_feeder_modules_expose_pool_lines():
    for m in FEEDER_MODULES:
        assert callable(getattr(m, "pool_lines")), m.__name__


def test_dual_exit_providers_expose_fetch_and_pool_lines():
    for m in DUAL_EXIT_MODULES:
        assert callable(getattr(m, "fetch")), m.__name__
        assert callable(getattr(m, "pool_lines")), m.__name__


def test_calendar_exception_uses_fetch_events():
    assert callable(calendar.fetch_events)
    assert callable(calendar.today_festival)
    assert callable(calendar.pool_lines)


def test_divination_exception_uses_roll(tmp_path):
    assert callable(divination.roll)
    result = divination.roll(_ctx(tmp_path))
    assert isinstance(result, dict) and "ok" in result


def test_vocab_exception_uses_pick():
    assert callable(vocab.pick)
    assert callable(vocab.pool_lines)


def test_pool_lines_offline_all_lists(monkeypatch, tmp_path):
    """全网失败：每个 feeder 的 pool_lines 都返回 list（fail-soft，不抛）。"""
    monkeypatch.setattr(net, "http_get", lambda *a, **k: None)
    ctx = _ctx(tmp_path)
    for m in FEEDER_MODULES:
        out = m.pool_lines(ctx)
        assert isinstance(out, list), m.__name__


def test_pool_lines_parse_back(monkeypatch, tmp_path):
    """池子行契约：`类别[-小类]|内容`，可被 parse_line 解析且 big/content 非空。"""
    payloads = {
        "open-meteo": json.dumps({
            "current": {"temperature_2m": 26.0, "weather_code": 0, "wind_speed_10m": 5.0},
            "daily": {"uv_index_max": [3.0]},
        }),
        "top.baidu.com": json.dumps({"data": {"cards": [{"content": [{"word": "iPhone 发布会"}]}]}}),
        "aihot": json.dumps({"items": [{"title": "AI 大事"}]}),
    }
    monkeypatch.setattr(net, "http_get", _stub_net(payloads))
    ctx = _ctx(tmp_path)
    for m in (weather, hot_search, ai_hot):
        for line in m.pool_lines(ctx):
            p = pool.parse_line(line)
            assert p is not None, line
            big, _sub, content = p
            assert big and content, line


# ── 注册表 schema + handler 解析 ───────────────────────────────


def test_builtin_registry_schema():
    reg = atoms.load_registry(atoms.BUILTIN_REGISTRY)
    assert len(reg) == 7
    for a in reg:
        assert REQUIRED_ATOM_KEYS <= set(a), a
        assert isinstance(a["group"], list)
        assert isinstance(a.get("enabled", True), bool)
        # 到期规则（注册表 schema）：B 段原子须自带时点（schedule 精确 / window 区间）；
        # A 段内置原子由 `delivery` 配置独家管理时点（config.OWNED_IDS），注册表里无时点；
        # 直投挂载点 category_deliver 默认关闭、经 --deliver 触发，属显式例外。
        if a.get("enabled", True) and a["id"] not in config.OWNED_IDS:
            assert a.get("schedule") is not None or a.get("window") is not None, a


def test_builtin_handlers_resolvable():
    reg = atoms.load_registry(atoms.BUILTIN_REGISTRY)
    home = Path(atoms.BUILTIN_REGISTRY).parent
    for a in reg:
        fn = atoms.resolve_handler(a["handler"], home)
        assert callable(fn), a


# ── handler 契约 build(ctx) -> dict | None ─────────────────────


def test_greeting_pool_handler_returns_title_content_tail(tmp_path):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool.txt").write_text("冷知识|人骨206块\n", encoding="utf-8")
    ctx = _ctx(tmp_path, atom_id="greeting_pool")
    out = atoms.call_handler(
        {"id": "greeting_pool", "handler": "greetings.builtins.greeting_pool:build"}, ctx
    )
    assert isinstance(out, dict)
    assert set(out) == {"title", "content", "tail"}
    assert out["content"]


def test_handler_empty_source_returns_none(tmp_path):
    """无内容 → handler 返回 None，call_handler fail-soft 也返回 None（静默）。"""
    ctx = _ctx(tmp_path, atom_id="greeting_pool")  # 无 pool.txt
    out = atoms.call_handler(
        {"id": "greeting_pool", "handler": "greetings.builtins.greeting_pool:build"}, ctx
    )
    assert out is None

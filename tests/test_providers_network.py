from datetime import datetime
from pathlib import Path

from greetings import atoms
from greetings import net
from greetings.providers import weather, hot_search, ai_hot, history, trivia


def _ctx(**kw):
    kw.setdefault("now", datetime(2026, 10, 13, 9, 0))
    kw.setdefault("home", Path("/tmp/greet-test"))
    kw.setdefault("atom_id", "x")
    kw.setdefault("group", "日常")
    kw.setdefault("rng", __import__("random").Random(1))
    kw.setdefault("slots", __import__("greetings.slots", fromlist=["default_slots"]).default_slots())
    return atoms.AtomContext(**kw)


def test_weather_pool_lines(monkeypatch, tmp_path):
    import json
    payload = {"current": {"temperature_2m": 26.0, "weather_code": 0, "wind_speed_10m": 5.0},
               "daily": {"uv_index_max": [3.0]}}
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps(payload))
    ctx = _ctx(home=tmp_path)
    assert weather.pool_lines(ctx) == ["天气|北京26°C，晴"]


def test_weather_priority_rain(monkeypatch, tmp_path):
    import json
    payload = {"current": {"temperature_2m": 22.0, "weather_code": 61, "wind_speed_10m": 5.0},
               "daily": {"uv_index_max": [3.0]}}
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps(payload))
    lines = weather.pool_lines(_ctx(home=tmp_path))
    assert "今儿有雨" in lines[1]


def test_hot_search_pool_lines(monkeypatch, tmp_path):
    import json
    payload = {"data": {"cards": [{"content": [{"word": "iPhone 发布会"}]}]}}
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps(payload))
    ctx = _ctx(home=tmp_path)
    lines = hot_search.pool_lines(ctx)
    assert lines and lines[0].startswith("热搜-")


def test_ai_hot_pool_lines(monkeypatch, tmp_path):
    import json
    payload = {"items": [{"title": "AI 大事"}]}
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps(payload))
    ctx = _ctx(home=tmp_path)
    assert ai_hot.pool_lines(ctx) == ["AI|AI 大事"]


def test_ai_hot_markdown_fallback(monkeypatch, tmp_path):
    md = "1. [AI 大事件](https://example.com/a)\n2. [模型发布](https://example.com/b)\n"
    monkeypatch.setattr(net, "http_get", lambda *a, **k: md)
    ctx = _ctx(home=tmp_path)
    assert ai_hot.pool_lines(ctx) == ["AI|AI 大事件", "AI|模型发布"]


def test_history_pool_lines(monkeypatch, tmp_path):
    import json
    payload = {"code": 200, "data": ["事件一", "事件二", "事件三", "事件四"]}
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps(payload))
    ctx = _ctx(home=tmp_path)
    assert history.pool_lines(ctx) == ["历史|事件一", "历史|事件二", "历史|事件三"]


def test_trivia_pool_lines(monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(net, "http_get", lambda *a, **k: json.dumps({"text": "A fact"}))
    ctx = _ctx(home=tmp_path)
    out = trivia.pool_lines(ctx)
    assert out[0].startswith("冷知识|")


def test_network_fail_soft(monkeypatch, tmp_path):
    monkeypatch.setattr(net, "http_get", lambda *a, **k: None)
    ctx = _ctx(home=tmp_path)
    assert weather.pool_lines(ctx) == []
    assert hot_search.pool_lines(ctx) == []
    assert ai_hot.pool_lines(ctx) == []
    assert history.pool_lines(ctx) == []
    assert trivia.pool_lines(ctx) == []

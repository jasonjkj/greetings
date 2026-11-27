from datetime import datetime
from pathlib import Path

from greetings.providers import update


def _stub_slots():
    class _S:
        def ending(self):
            return ["查天气", "看热搜", "抽个签"]
    return _S()


def test_update_writes_pool_and_snapshot(tmp_path, monkeypatch):
    home = tmp_path
    (home / "references").mkdir(parents=True, exist_ok=True)
    (home / "references" / "pool.txt").write_text(
        "# 静态内容（手工维护，不动）\n你好呀\n# 动态内容（--update 每日覆盖，勿手改）\n旧动态行\n", encoding="utf-8")
    import greetings.providers.weather as W
    import greetings.providers.hot_search as H
    monkeypatch.setattr(W, "pool_lines", lambda ctx: ["天气|北京26°C，晴"])
    monkeypatch.setattr(H, "pool_lines", lambda ctx: ["热搜-科技|iPhone 发布会"])
    monkeypatch.setattr("greetings.providers.lunar.pool_lines", lambda ctx: [])
    monkeypatch.setattr("greetings.providers.calendar.pool_lines", lambda ctx: [])
    monkeypatch.setattr("greetings.providers.trivia.pool_lines", lambda ctx: [])
    monkeypatch.setattr("greetings.providers.history.pool_lines", lambda ctx: [])
    from greetings import pool
    monkeypatch.setattr(pool, "load_config", lambda: {"time_slots": {}, "categories": {}, "sources": {}})
    rc = update.run(home, pool.load_config(), slots=_stub_slots(), now=datetime(2026, 10, 13, 9, 0))
    assert rc == 0
    text = (home / "references" / "pool.txt").read_text(encoding="utf-8")
    assert "# 静态内容（手工维护，不动）" in text and "你好呀" in text
    assert "天气|北京26°C，晴" in text and "热搜-科技|iPhone 发布会" in text
    assert "旧动态行" not in text
    snap = (home / "data" / "snapshots" / "2026-10-13.json").read_text(encoding="utf-8")
    assert '"weather"' in snap and '"date"' in snap and '"ending"' in snap


def test_update_fail_soft_all_empty(tmp_path, monkeypatch):
    home = tmp_path
    from greetings import pool
    monkeypatch.setattr(pool, "load_config", lambda: {"time_slots": {}, "categories": {}, "sources": {}})
    rc = update.run(home, pool.load_config(), slots=_stub_slots(), now=datetime(2026, 10, 13, 9, 0))
    assert rc == 0
    text = (home / "references" / "pool.txt").read_text(encoding="utf-8")
    assert "# 静态内容" in text and "# 动态内容" in text
    snap = (home / "data" / "snapshots" / "2026-10-13.json").read_text(encoding="utf-8")
    assert '"date"' in snap


def test_update_resets_used(tmp_path, monkeypatch):
    home = tmp_path
    (home / "cron").mkdir(parents=True, exist_ok=True)
    (home / "cron" / "chitchat-used.json").write_text('["a|b|c"]', encoding="utf-8")
    from greetings import pool
    monkeypatch.setattr(pool, "load_config", lambda: {"time_slots": {}, "categories": {}, "sources": {}})
    update.run(home, pool.load_config(), slots=_stub_slots(), now=datetime(2026, 10, 13, 9, 0))
    assert (home / "cron" / "chitchat-used.json").read_text(encoding="utf-8") == "[]"

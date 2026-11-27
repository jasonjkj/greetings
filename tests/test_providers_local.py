from datetime import datetime
from pathlib import Path

from greetings import atoms
from greetings import providers
from greetings.providers import lunar, calendar, divination


def _ctx(home, **kw):
    kw.setdefault("now", datetime(2026, 10, 13, 9, 0))
    kw.setdefault("home", home)
    kw.setdefault("atom_id", "x")
    kw.setdefault("group", "日常")
    kw.setdefault("rng", __import__("random").Random(1))
    kw.setdefault("slots", __import__("greetings.slots", fromlist=["default_slots"]).default_slots())
    return atoms.AtomContext(**kw)


def test_lunar_without_python_returns_empty(tmp_path):
    import sys

    class _Boom:
        def find_module(self, name, path=None):
            if name == "lunar_python":
                raise ImportError("no lunar")
            return None

    blocker = _Boom()
    sys.meta_path.insert(0, blocker)
    try:
        assert lunar.fetch(_ctx(tmp_path)) == []
    finally:
        sys.meta_path.remove(blocker)


def test_calendar_fetch_uses_data(tmp_path):
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "calendar" / "holidays_china.json").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "calendar" / "holidays_china.json").write_text(
        '{"holidays": [{"name": "元旦", "dates": ["2026-01-01"]}]}', encoding="utf-8")
    (tmp_path / "data" / "calendar" / "themes" / "theme_calendar.yaml").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "calendar" / "themes" / "theme_calendar.yaml").write_text(
        "world_holidays: []\nworld_days: []\nsolar_terms: []\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    ctx.now = datetime(2026, 1, 1, 9, 0)
    out = calendar.pool_lines(ctx)
    assert any("节日|今天是元旦" in l for l in out)


def test_divination_roll_default_pool(tmp_path):
    d = divination.roll(_ctx(tmp_path))
    assert d.get("ok") is True and d.get("sign")


def test_data_path_external_over_default(tmp_path):
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "divination-pool.yaml").write_text("x", encoding="utf-8")
    p = providers.data_path(tmp_path, "divination-pool.yaml", "divination-pool-example.json")
    assert p is not None and p.name == "divination-pool.yaml"

import json
import time as _time

from greetings import pool


def _at(hour, cfg, pool_path, used_path):
    t = _time.struct_time((2026, 9, 3, hour, 0, 0, 3, 246, -1))
    return pool.pick(cfg, now=t, pool_path=pool_path, used_path=used_path)


def _pool(tmp_path, lines):
    p = tmp_path / "pool.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _cfg_common():
    return {"categories": {
        "天气": {"slots": ["白天", "晚上"], "weight": 1.0},
        "历史": {"slots": ["白天", "晚上"], "weight": 1.0},
    }, "time_slots": {"白天": {"start": 7, "end": 21}}}


def _write_used(tmp_path, keys):
    if keys is None:
        return None
    u = tmp_path / "used.json"
    u.write_text(json.dumps(keys), encoding="utf-8")
    return u


def test_dedup_filters_used(tmp_path):
    cfg = _cfg_common()
    p = _pool(tmp_path, ["天气|a", "历史|b"])
    u = _write_used(tmp_path, ["天气||a"])
    chosen = _at(9, cfg, p, u)
    assert chosen["big"] == "历史"  # 唯一未用


def test_exhausted_resets_used(tmp_path):
    cfg = _cfg_common()
    p = _pool(tmp_path, ["天气|a"])
    u = _write_used(tmp_path, ["天气||a"])
    chosen = _at(9, cfg, p, u)
    assert chosen is not None
    assert json.loads(u.read_text(encoding="utf-8")) == []  # 已清仓


def test_unknown_category_skipped(tmp_path):
    cfg = _cfg_common()
    p = _pool(tmp_path, ["神秘类|x", "天气|a"])
    u = _write_used(tmp_path, None)
    chosen = _at(9, cfg, p, u)
    assert chosen["big"] == "天气"


def test_slot_filter(tmp_path):
    cfg = _cfg_common()
    p = _pool(tmp_path, ["天气|a", "历史|b"])
    u = _write_used(tmp_path, None)
    chosen = _at(9, cfg, p, u)
    assert chosen["big"] in ("天气", "历史")


def test_silent_slot_returns_none(tmp_path):
    cfg = {"categories": {"天气": {"slots": ["白天"], "weight": 1.0}},
           "time_slots": {"静默": {"start": 21, "end": 7}}}
    p = _pool(tmp_path, ["天气|a"])
    assert _at(22, cfg, p, None) is None


def test_ai_category_aggregates(tmp_path):
    cfg = _cfg_common()
    cfg["categories"]["AI"] = {"slots": ["白天", "晚上"], "weight": 99.0}
    p = _pool(tmp_path, ["AI|t1", "AI|t2"])
    u = _write_used(tmp_path, None)
    chosen = _at(9, cfg, p, u)
    assert sorted(chosen["_ai_titles"]) == ["t1", "t2"]


def test_fixed_categories_excluded(tmp_path):
    cfg = _cfg_common()
    cfg["categories"]["天气"] = {"fixed": True, "slots": ["白天", "晚上"], "weight": 99.0}
    cfg["categories"]["热搜"] = {"fixed": True, "slots": ["白天", "晚上"], "weight": 99.0}
    p = _pool(tmp_path, ["天气|a", "热搜|b", "历史|c"])
    u = _write_used(tmp_path, None)
    for _ in range(20):
        chosen = _at(9, cfg, p, u)
        assert chosen["big"] == "历史"


def test_empty_pool_returns_none(tmp_path):
    cfg = _cfg_common()
    p = _pool(tmp_path, ["# 只有注释"])
    assert _at(9, cfg, p, None) is None


def test_missing_pool_returns_none(tmp_path):
    cfg = _cfg_common()
    p = tmp_path / "no-such/pool.txt"
    assert _at(9, cfg, p, None) is None
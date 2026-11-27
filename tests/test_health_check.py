# tests/test_health_check.py
from datetime import datetime
from greetings import atoms, slots as slots_mod
from greetings.builtins import health_check


NOW = datetime(2026, 10, 14, 7, 5)


def _ctx(tmp_path, checks=None):
    s = slots_mod.Slots(cron_health=lambda: checks or [])
    return atoms.AtomContext(
        now=NOW,
        atom_id="health_check",
        group="日常",
        home=tmp_path,
        rng=__import__("random").Random(1),
        slots=s,
    )


def test_edge_trigger_fail_silent_recover(tmp_path):
    fail = [("热搜", "fail", "0 命中")]
    first = health_check._update_and_report(tmp_path, fail, NOW)
    assert "挂了" in first
    assert health_check._update_and_report(tmp_path, fail, NOW) == ""      # 持续挂 → 静默
    assert "已恢复" in health_check._update_and_report(tmp_path, [("热搜", "ok", "")], NOW)


def test_all_ok_silent(tmp_path):
    assert health_check._update_and_report(tmp_path, [("热搜", "ok", "")], NOW) == ""


def test_build_alerts_when_all_sources_fail(tmp_path, monkeypatch):
    monkeypatch.setattr("greetings.net.http_get", lambda *a, **k: None)   # 全源失败（无网）
    out = health_check.build(_ctx(tmp_path))
    assert out is not None and out["title"] == "体检" and "挂了" in out["content"]

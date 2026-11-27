import json
from unittest import mock

from greetings import engine, render, slots as slots_mod


class FakeRNG:
    def __init__(self, val):
        self.val = val

    def random(self):
        return self.val


def _stub_slots(**kw):
    base = {
        "scenario_invite": lambda: ("", False),
        "llm_polish": lambda t: t,
        "mood_prefix": lambda: "",
        "mood_tail": lambda: "",
        "poem_tail": lambda: "",
    }
    base.update(kw)
    return slots_mod.Slots(**base)


def _chosen(big):
    return {"big": big, "sub": None, "content": "世界人口总数已达到60亿"}


def _call(big, tmp_path, rnd=0.9, slots=None):
    with mock.patch.object(engine.pool, "pick", return_value=_chosen(big)):
        return engine.cron_pool_greeting(
            {}, slots=slots or _stub_slots(), rng=FakeRNG(rnd),
            pool_path=tmp_path / "pool.txt", used_path=tmp_path / "u.json")


def test_noninteractive_history_gets_writeback_marker(tmp_path):
    out = _call("历史", tmp_path)
    assert out is not None
    assert render.MIRROR_SESSION_MARKER in out


def test_cold_knowledge_gets_writeback_marker(tmp_path):
    out = _call("冷知识", tmp_path)
    assert render.MIRROR_SESSION_MARKER in out


def test_marker_on_own_line(tmp_path):
    out = _call("历史", tmp_path)
    assert out.splitlines()[-1].strip() == render.MIRROR_SESSION_MARKER


def test_skip_when_probability_low(tmp_path):
    assert _call("历史", tmp_path, rnd=0.1) is None


def test_none_when_no_pick(tmp_path):
    with mock.patch.object(engine.pool, "pick", return_value=None):
        out = engine.cron_pool_greeting(
            {}, slots=_stub_slots(), rng=FakeRNG(0.9),
            pool_path=tmp_path / "p", used_path=tmp_path / "u.json")
    assert out is None


def test_used_marked_after_send(tmp_path):
    u = tmp_path / "u.json"
    out = _call("历史", tmp_path)
    assert out is not None
    assert json.loads(u.read_text(encoding="utf-8")) == ["历史||世界人口总数已达到60亿"]


def test_title_line_prepended_for_multiline(tmp_path):
    out = _call("冷知识", tmp_path)
    assert out.startswith("冷知识：\n\n")


def test_factual_category_skips_polish(tmp_path):
    seen = []
    s = _stub_slots(llm_polish=lambda t: seen.append(t) or t)
    _call("黄历", tmp_path, slots=s)
    assert seen == []  # 黄历不润色


def test_invite_appended_after_content(tmp_path):
    """能力/邀约尾巴挂在正文末尾（2026-10-30 主人定调，不再前置）。"""
    s = _stub_slots(scenario_invite=lambda: ("🎭 能力邀约尾巴", True))
    out = _call("冷知识", tmp_path, slots=s)
    assert out is not None
    assert out.index("世界人口总数已达到60亿") < out.index("🎭 能力邀约尾巴")
    assert out.index("🎭 能力邀约尾巴") < out.index(render.MIRROR_SESSION_MARKER)

import random

from greetings import slots


class FakeRNG:
    def __init__(self, val):
        self.val = val

    def random(self):
        return self.val

    def choice(self, seq):
        return seq[0]


def _slots(val):
    return slots.default_slots(rng=FakeRNG(val))


def test_mood_tail_hits_low_probability():
    tail = _slots(0.1).mood_tail()
    assert tail.startswith("\n\n")
    assert ("心情" in tail) or ("状态" in tail)


def test_mood_tail_misses():
    assert _slots(0.5).mood_tail() == ""


def test_mood_prefix_default_empty():
    assert _slots(0.5).mood_prefix() == ""


def test_poem_tail_misses():
    assert _slots(0.99).poem_tail() == ""


def test_poem_tail_hits():
    pt = _slots(0.1).poem_tail()
    assert pt.startswith("\n\n")
    assert pt.strip()  # 有一句诗


def test_poems_four_seasons():
    assert set(slots.POEMS) == {"春", "夏", "秋", "冬"}


def test_ending_cursor_rotation_and_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    s = slots.default_slots()
    t1 = s.ending()
    t2 = s.ending()
    assert len(t1) == 3
    assert len(t2) == 3
    assert t1 != t2  # 游标前进，防重
    assert (tmp_path / "data" / "ending-cursor.json").exists()


def test_ending_cursor_survives_reload(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    first = slots.default_slots().ending()
    again = slots.default_slots().ending()
    assert again != first  # 第二条进程从文件续游标


def test_scenario_invite_default_off():
    assert slots.default_slots().scenario_invite() == ("", False)


def test_llm_polish_fallback():
    assert slots.default_slots().llm_polish("原文") == "原文"


def test_divination_default_none():
    assert slots.default_slots().divination_roll() is None


def test_should_send_default_true():
    assert slots.default_slots().should_send(None, "x") is True


def test_profession_rec_default_empty():
    assert slots.default_slots().profession_rec(["节日"], 3) == []


def test_new_slots_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    s = slots.default_slots()
    assert s.todo_items() == []
    assert s.nickname() == ""
    assert s.mood_state() == {"mood": "默认", "emoji": ""}
    assert s.cron_health() == []
    assert s.morning_image() is None


def test_default_slots_reads_todo_file(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "todo.md").write_text(
        "## 🟡 今天\n- [ ] [b1] 给植物换盆浇水 (added: 2026-10-01)\n", encoding="utf-8")
    assert slots.default_slots().todo_items()[0]["id"] == "b1"


def test_chances_param_overrides_probability(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    # mood_tail 概率拉到 1.0 → 必中（rng.random()=0.99 < 1.0）
    s = slots.default_slots(rng=FakeRNG(0.99), chances={"mood_tail": 1.0})
    assert s.mood_tail()

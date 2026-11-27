import datetime
import random
from unittest import mock

from greetings import atoms, engine, render, slots as slots_mod


class FakeRNG:
    def __init__(self, val):
        self.val = val

    def random(self):
        return self.val

    def choice(self, seq):
        return seq[0]

    def choices(self, seq, weights=None, k=1):
        return [seq[0]]

    def sample(self, seq, k):
        return sorted(seq[:k])


def _now(hour, minute=10):
    return datetime.datetime(2026, 9, 3, hour, minute)


def _home(tmp_path):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    return tmp_path


def _pool_lines(tmp_path, lines):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    p = tmp_path / "references" / "pool.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _stub_slots():
    base = {
        "scenario_invite": lambda: ("", False),
        "llm_polish": lambda t: t,
        "mood_prefix": lambda: "",
        "mood_tail": lambda: "",
        "poem_tail": lambda: "",
        "should_send": lambda now, aid: True,
    }
    return slots_mod.Slots(**base)


def test_main_goodnight_at_2230(tmp_path, capsys):
    rng = FakeRNG(0.5)
    rc = engine.main(["--cron"], now=_now(22, 30), rng=rng, home=_home(tmp_path))
    out = capsys.readouterr().out
    assert rc == 0
    assert "晚安" in out or "睡前" in out


def test_main_info_pack_at_9(tmp_path, capsys):
    _pool_lines(tmp_path, ["热搜-社会|事故新闻", "AI|AI消息"])
    rc = engine.main(["--cron"], now=_now(9), rng=FakeRNG(0.9), home=_home(tmp_path))
    out = capsys.readouterr().out
    assert rc == 0
    assert "事故新闻" in out and render.MIRROR_SESSION_MARKER in out


def test_main_pool_greeting_when_guards_pass(tmp_path, capsys):
    _pool_lines(tmp_path, ["冷知识|x"])
    rc = engine.main(["--cron"], now=_now(11), rng=FakeRNG(0.9), home=_home(tmp_path))
    out = capsys.readouterr().out
    assert rc == 0
    assert out  # 有输出


def test_main_empty_pool_silent(tmp_path, capsys):
    rc = engine.main(["--cron"], now=_now(10), rng=FakeRNG(0.9), home=_home(tmp_path))
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_greeting_pool_build_protocol(tmp_path):
    _pool_lines(tmp_path, ["冷知识|人骨206块"])
    ctx = atoms.AtomContext(now=_now(9), atom_id="greeting_pool", group="日常",
                            home=tmp_path, rng=FakeRNG(0.9), slots=_stub_slots())
    out = atoms.call_handler({"id": "greeting_pool",
                              "handler": "greetings.builtins.greeting_pool:build"}, ctx)
    assert out is not None
    assert set(out) == {"title", "content", "tail"}


def test_souljournal_goodnight_protocol(tmp_path):
    ctx = atoms.AtomContext(now=_now(22), atom_id="souljournal", group="日常",
                            home=tmp_path, rng=FakeRNG(0.5), slots=_stub_slots())
    out = atoms.call_handler({"id": "souljournal",
                              "handler": "greetings.builtins.souljournal:goodnight"}, ctx)
    assert out is not None
    assert out["title"] == "晚安"
    assert "晚上好" in out["content"]
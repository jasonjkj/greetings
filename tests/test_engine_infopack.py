from unittest import mock

from greetings import engine, render, slots as slots_mod


def _slots(**kw):
    base = {"should_send": lambda now, aid: True,
            "divination_roll": lambda: None,
            "ending": lambda: [],
            "mood_tail": lambda: ""}
    base.update(kw)
    return slots_mod.Slots(**base)


def _call(cfg, pack_text, tail=("尾", False), pool_path=None):
    with mock.patch.object(engine.render, "build_info_pack", return_value=pack_text), \
         mock.patch.object(engine.render, "compose_ending", return_value=tail):
        return engine.cron_info_pack_greeting(cfg, slots=_slots(), pool_path=pool_path)


def test_marker_when_no_mood(tmp_path):
    out = _call({"info_pack": {"enabled": True}}, "正文")
    assert out is not None
    assert render.MIRROR_SESSION_MARKER in out


def test_marker_when_mood(tmp_path):
    out = _call({"info_pack": {"enabled": True}}, "正文", tail=("今天心情怎么样？", True))
    assert render.MIRROR_SESSION_MARKER in out


def test_marker_on_own_line(tmp_path):
    out = _call({"info_pack": {"enabled": True}}, "正文")
    assert out.splitlines()[-1].strip() == render.MIRROR_SESSION_MARKER


def test_disabled_returns_none(tmp_path):
    assert _call({"info_pack": {"enabled": False}}, "正文") is None


def test_no_data_returns_none(tmp_path):
    assert _call({"info_pack": {"enabled": True}}, None) is None


def _guard(should_send):
    return engine.scene_active(_slots(should_send=should_send))


def test_active_true():
    # should_send 被拒（不可投递）→ 判定为戏中
    assert _guard(lambda now, aid: False) is True


def test_parked_false():
    assert _guard(lambda now, aid: True) is False


def test_no_session_false():
    # 缺省 slots 一律放行 → 不判定戏中
    assert engine.scene_active(slots_mod.default_slots()) is False


def test_reader_exception_fail_soft():
    def boom(now, aid):
        raise RuntimeError("no store")
    assert _guard(boom) is False


def test_is_user_recently_active_injected():
    s = _slots(should_send=lambda now, aid: aid != "active:600")
    assert engine.is_user_recently_active(s, 600) is True
    assert engine.is_user_recently_active(s, 60) is False


def test_is_user_recently_active_fail_soft():
    def boom(now, aid):
        raise RuntimeError("no db")
    assert engine.is_user_recently_active(_slots(should_send=boom), 600) is False
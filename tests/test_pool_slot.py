import time as _time

from greetings import pool


class FakeLocaltime:
    def __init__(self, hour):
        self.hour = hour

    def localtime(self):
        return _time.struct_time((2026, 9, 3, self.hour, 0, 0, 3, 246, -1))


def _cfg():
    return {"time_slots": {
        "白天": {"start": 7, "end": 21},
        "晚上": {"start": 21, "end": 23},
        "静默": {"start": 23, "end": 7},  # 跨零点
    }}


def _at(hour, cfg=None):
    return pool.current_slot(cfg or _cfg(), now=FakeLocaltime(hour).localtime())


def test_day():
    assert _at(9) == "白天"
    assert _at(20) == "白天"


def test_night():
    assert _at(21) == "晚上"
    assert _at(22) == "晚上"


def test_silent_wrap_midnight():
    assert _at(23) == "静默"
    assert _at(2) == "静默"
    assert _at(6) == "静默"


def test_boundary():
    assert _at(7) == "白天"   # start 含
    assert _at(6) == "静默"   # end 不含
    assert _at(21) == "晚上"  # end 不含 → 归晚上


def test_default_when_no_slots():
    assert pool.current_slot({}, now=FakeLocaltime(9).localtime()) == "白天"

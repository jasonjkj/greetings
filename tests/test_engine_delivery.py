import datetime
from greetings import engine, slots as slots_mod


class R:
    def __init__(self, v):
        self.v = v

    def random(self):
        return self.v

    def choice(self, s):
        return s[0]

    def choices(self, s, weights=None, k=1):
        return [s[0]]

    def sample(self, s, k):
        return sorted(s[:k])


def _home(tmp_path):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    return tmp_path


def _pool(tmp_path, lines):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _slots():
    return slots_mod.Slots(
        todo_items=lambda: [{"prio": "high", "id": "a", "text": "交季度报告给老板"}],
        nickname=lambda: "",
        morning_image=lambda: None,
        cron_health=lambda: [],
        mood_state=lambda: {"mood": "默认", "emoji": ""},
    )


def test_morning_at_0830(tmp_path, capsys):
    _pool(tmp_path, ["天气|北京26°C，晴"])
    rc = engine.main(
        ["--cron"],
        now=datetime.datetime(2026, 10, 14, 8, 30),
        rng=R(0.9),
        home=_home(tmp_path),
        slots=_slots(),
    )
    out = capsys.readouterr().out
    assert rc == 0 and "天气：" in out


def test_evening_todo_at_2200(tmp_path, capsys):
    rc = engine.main(
        ["--cron"],
        now=datetime.datetime(2026, 10, 14, 22, 0),
        rng=R(0.9),
        home=_home(tmp_path),
        slots=_slots(),
    )
    assert "待办" in capsys.readouterr().out


def test_no_greeting_outside_configured_hours(tmp_path, capsys):
    _pool(tmp_path, ["冷知识|x"])
    engine.main(
        ["--cron"],
        now=datetime.datetime(2026, 10, 14, 10, 0),
        rng=R(0.9),
        home=_home(tmp_path),
        slots=_slots(),
    )
    assert capsys.readouterr().out == ""  # 10 点不在 [11,14,17,20]


def test_pool_greeting_at_11(tmp_path, capsys):
    _pool(tmp_path, ["冷知识|x"])
    engine.main(
        ["--cron"],
        now=datetime.datetime(2026, 10, 14, 11, 0),
        rng=R(0.9),
        home=_home(tmp_path),
        slots=_slots(),
    )
    assert capsys.readouterr().out


def test_cron_runs_external_due_atom(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "handlers.py").write_text(
        "def hi(ctx):\n    return {'title':'x','content':'外部原子触发','tail':None}\n",
        encoding="utf-8",
    )
    (tmp_path / "registry.json").write_text(
        '[{"id":"ext","group":["日常"],"schedule":"13:00","handler":"handlers.py:hi","enabled":true}]',
        encoding="utf-8",
    )
    engine.main(
        ["--cron"],
        now=datetime.datetime(2026, 10, 14, 13, 0),
        rng=R(0.9),
        home=tmp_path,
        slots=_slots(),
    )
    assert "外部原子触发" in capsys.readouterr().out


def test_now_arg(tmp_path, capsys):
    _pool(tmp_path, ["天气|北京26°C，晴"])
    engine.main(
        ["--cron", "--now", "2026-10-14T08:30"],
        rng=R(0.9),
        home=_home(tmp_path),
        slots=_slots(),
    )
    assert "天气：" in capsys.readouterr().out
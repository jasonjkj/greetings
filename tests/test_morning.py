from datetime import datetime, timedelta
from greetings import atoms, slots as slots_mod
from greetings.builtins import morning


def _slots(tmp_path, todo_items=None, nick="", image=None):
    return slots_mod.Slots(
        todo_items=lambda: todo_items or [], nickname=lambda: nick,
        morning_image=lambda: image, mood_state=lambda: {"mood": "默认", "emoji": ""})


def _ctx(tmp_path, rng, now=None, **kw):
    return atoms.AtomContext(now=now or datetime(2026, 10, 14, 8, 30), atom_id="morning",
                             group="日常", home=tmp_path, rng=rng, slots=_slots(tmp_path, **kw))


def _pool(tmp_path, lines):
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


class R:
    def __init__(self, v): self.v = v
    def random(self): return self.v
    def choice(self, s): return s[0]


def test_image_egg_early_return(tmp_path):
    _pool(tmp_path, [])
    out = morning.build(_ctx(tmp_path, R(0.0), todo_items=[], image="一张图"))
    assert out["content"] == "一张图"


def test_compose_blocks(tmp_path):
    _pool(tmp_path, ["天气|北京26°C，晴", "黄历|农历二〇二六年。宜祭祀、祈福，忌开市。今日丁丑"])
    out = morning.build(_ctx(tmp_path, R(0.9), nick="小可爱",
                              todo_items=[{"prio": "high", "id": "a1", "text": "交季度报告给老板"}]))
    body = out["content"]
    assert body.startswith("醒了？：\n")          # 首行冒号标题
    assert "待办：交季度报告给老板" in body
    assert "天气：" in body and "北京26°C" in body
    assert "黄历：" in body
    assert (tmp_path / "data" / "morning-mentioned.json").exists()


def test_todo_dedup_window(tmp_path):
    _pool(tmp_path, [])
    import json
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    mentioned = (datetime(2026, 10, 14) - timedelta(days=1)).strftime("%Y-%m-%d")
    (tmp_path / "data" / "morning-mentioned.json").write_text(
        json.dumps({"days": 3, "todo": {"a1": mentioned}}), encoding="utf-8")
    out = morning.build(_ctx(tmp_path, R(0.9),
                             todo_items=[{"prio": "high", "id": "a1", "text": "交季度报告给老板"}]))
    assert "待办" not in out["content"]           # 近邻窗口内 → 跳过

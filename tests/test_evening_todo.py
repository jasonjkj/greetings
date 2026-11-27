from datetime import datetime
from greetings import atoms, slots as slots_mod
from greetings.builtins import evening_todo


def _ctx(tmp_path, todo_items):
    s = slots_mod.Slots(todo_items=lambda: todo_items)
    return atoms.AtomContext(now=datetime(2026, 10, 14, 22, 0), atom_id="evening_todo",
                             group="日常", home=tmp_path,
                             rng=__import__("random").Random(1), slots=s)


def test_silent_when_no_todo(tmp_path):
    assert evening_todo.build(_ctx(tmp_path, [])) is None


def test_lists_all_todos(tmp_path):
    out = evening_todo.build(_ctx(tmp_path, [
        {"prio": "high", "id": "a", "text": "交季度报告给老板"},
        {"prio": "low", "id": "b", "text": "整理相册备份照片"}]))
    assert out["title"] == "睡前待办"
    assert "2 条待办" in out["content"]
    assert "・交季度报告给老板" in out["content"] and "・整理相册备份照片" in out["content"]

import random
import shutil
from datetime import datetime
from pathlib import Path

from greetings import atoms

HOME = Path(__file__).resolve().parent.parent


def _ctx(now=None, group="日常"):
    return atoms.AtomContext(
        now=now or datetime(2026, 9, 3, 9, 0),
        atom_id="t", group=group, home=HOME,
        rng=random.Random(1), slots=None)


def test_load_registry_single(tmp_path):
    r = tmp_path / "r.json"
    r.write_text('[{"id":"a","handler":"m:f"}]', encoding="utf-8")
    reg = atoms.load_registry(r)
    assert len(reg) == 1 and reg[0]["id"] == "a"


def test_load_registry_merges_override(tmp_path):
    b = tmp_path / "b.json"
    ex = tmp_path / "e.json"
    b.write_text('[{"id":"a","x":1},{"id":"b","x":2}]', encoding="utf-8")
    ex.write_text('[{"id":"a","x":9}]', encoding="utf-8")
    reg = atoms.load_registry(b, ex)  # 后加载者覆盖同 id
    ids = [a["id"] for a in reg]
    assert ids == ["a", "b"]
    assert reg[0]["x"] == 9


def test_load_registry_missing_skipped(tmp_path):
    reg = atoms.load_registry(tmp_path / "no-such.json")
    assert reg == []


def test_load_builtin_registry():
    reg = atoms.load_registry(atoms.BUILTIN_REGISTRY)
    ids = {a["id"] for a in reg}
    assert {"greeting_pool", "info_pack", "souljournal"} <= ids


def test_resolve_module_handler():
    fn = atoms.resolve_handler("greetings.slots:default_slots", HOME)
    assert callable(fn)


def test_resolve_file_handler(tmp_path):
    hp = tmp_path / "handlers.py"
    hp.write_text("def hello(ctx):\n    return {'title': 't'}\n", encoding="utf-8")
    fn = atoms.resolve_handler("handlers.py:hello", tmp_path)
    assert callable(fn)
    assert fn(None)["title"] == "t"


def test_resolve_bad_ref_raises(tmp_path):
    try:
        atoms.resolve_handler("no:such:path", tmp_path)
        assert False, "should raise"
    except atoms.AtomError:
        pass


def test_call_handler_exception_none(tmp_path):
    hp = tmp_path / "bomb.py"
    hp.write_text("def boom(ctx):\n    raise RuntimeError('x')\n", encoding="utf-8")
    atom = {"handler": "bomb.py:boom"}
    assert atoms.call_handler(atom, _ctx()) is None


def test_call_handler_none_result(tmp_path):
    hp = tmp_path / "nil.py"
    hp.write_text("def nilc(ctx):\n    return None\n", encoding="utf-8")
    assert atoms.call_handler({"handler": "nil.py:nilc"}, _ctx()) is None


def test_call_handler_non_dict_result(tmp_path):
    hp = tmp_path / "strs.py"
    hp.write_text("def st(ctx):\n    return 42\n", encoding="utf-8")
    assert atoms.call_handler({"handler": "strs.py:st"}, _ctx()) is None


def _at(h, m=0):
    return datetime(2026, 9, 3, h, m)


def test_due_schedule_exact():
    reg = [{"id": "ip", "group": ["日常"], "schedule": "09:00", "enabled": True}]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(9))] == ["ip"]
    assert atoms.due_atoms(reg, _at(10)) == []


def test_due_window_inclusive():
    reg = [{"id": "gp", "group": ["日常"], "window": ["06:00", "23:00"], "enabled": True}]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(6))] == ["gp"]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(23))] == ["gp"]
    assert atoms.due_atoms(reg, _at(5)) == []


def test_due_cross_midnight():
    reg = [{"id": "sj", "group": ["日常"], "window": ["21:00", "07:00"], "enabled": True}]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(23))] == ["sj"]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(2))] == ["sj"]
    assert atoms.due_atoms(reg, _at(12)) == []


def test_due_group_filter():
    reg = [{"id": "a", "group": ["日常"], "schedule": "09:00", "enabled": True},
           {"id": "b", "group": ["晚安"], "schedule": "09:00", "enabled": True}]
    assert [a["id"] for a in atoms.due_atoms(reg, _at(9), group="日常")] == ["a"]


def test_due_disabled_excluded():
    reg = [{"id": "a", "group": ["日常"], "schedule": "09:00", "enabled": False}]
    assert atoms.due_atoms(reg, _at(9)) == []
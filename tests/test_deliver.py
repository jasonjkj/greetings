from datetime import datetime

from greetings import atoms, engine, slots as slots_mod
from greetings.builtins import category_deliver


def _ctx(home, atom_id="category_deliver"):
    return atoms.AtomContext(
        now=datetime(2026, 10, 13, 9, 0),
        atom_id=atom_id,
        group="日常",
        home=home,
        rng=__import__("random").Random(1),
        slots=slots_mod.default_slots(),
    )


def test_category_deliver_from_snapshot(tmp_path):
    snap = tmp_path / "data" / "snapshots"
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "2026-10-13.json").write_text(
        '{"date":"2026-10-13","trivia":"涨知识了"}', encoding="utf-8")
    out = category_deliver.build(_ctx(tmp_path))
    assert out and out["content"] and "涨知识了" in out["content"]


def test_category_deliver_no_snapshot_returns_none(tmp_path):
    assert category_deliver.build(_ctx(tmp_path)) is None


def test_main_list_atoms_and_deliver(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr("greetings.paths.greet_home", lambda: tmp_path)
    rc = engine.main(["--list-atoms"])
    out = capsys.readouterr().out
    assert rc == 0 and "greeting_pool" in out
    # deliver 未启用 atom → 静默 0
    rc = engine.main(["--deliver", "category_deliver"], home=tmp_path)
    assert rc == 0

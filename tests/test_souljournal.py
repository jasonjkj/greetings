from datetime import datetime
from greetings import atoms, slots as slots_mod
from greetings.builtins import souljournal


def _ctx(tmp_path, mood):
    s = slots_mod.Slots(mood_state=lambda: {"mood": mood, "emoji": ""})
    return atoms.AtomContext(now=datetime(2026, 10, 14, 22, 30), atom_id="souljournal",
                             group="日常", home=tmp_path,
                             rng=__import__("random").Random(1), slots=s)


def test_mood_state_drives_opener(tmp_path):
    out = souljournal.goodnight(_ctx(tmp_path, "热烈"))
    assert souljournal._OPENERS["热烈"].splitlines()[0] in out["content"]

from datetime import datetime

from greetings import atoms
from greetings.providers import vocab

VOCAB_MD = """# 单词本

| 单词 | 释义 | 词根词缀 | 记忆方法 | 例句 | 添加日期 | 复习次数 | 最后复习 |
|------|------|----------|----------|------|----------|----------|----------|
| **apple** /ˈæpl/ | n. 苹果 | ap-（…） | 记一下 | There is an apple. 那有个苹果。 | 2026-01-01 | 0 |  |
"""


def _ctx(home):
    return atoms.AtomContext(now=datetime(2026, 10, 13, 9, 0), atom_id="vocab", group="日常",
                             home=home, rng=__import__("random").Random(1),
                             slots=__import__("greetings.slots", fromlist=["default_slots"]).default_slots())


def test_vocab_no_file_returns_empty(tmp_path):
    assert vocab.pick(_ctx(tmp_path))["ok"] is False


def test_vocab_picks_and_writes(tmp_path):
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "vocab.md").write_text(VOCAB_MD, encoding="utf-8")
    ctx = _ctx(tmp_path)
    r = vocab.pick(ctx)
    assert r["ok"] is True and r["word"] == "apple" and r["review_count"] == 1
    after = (tmp_path / "data" / "vocab.md").read_text(encoding="utf-8")
    assert "|1|" in after


def test_vocab_pool_lines(tmp_path):
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "vocab.md").write_text(VOCAB_MD, encoding="utf-8")
    lines = vocab.pool_lines(_ctx(tmp_path))
    assert lines and lines[0].startswith("单词|")

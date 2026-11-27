import json
import os

from greetings import pool


def test_key_format():
    k1 = pool._used_key({"big": "天气", "sub": None, "content": "北京25°C"})
    k2 = pool._used_key({"big": "天气", "sub": None, "content": "北京25°C"})
    assert k1 == k2  # 内容相同 → 键相同（跨进程稳定）
    assert k1 == "天气||北京25°C"


def test_sub_in_key():
    k1 = pool._used_key({"big": "热搜", "sub": "科技", "content": "x"})
    k2 = pool._used_key({"big": "热搜", "sub": "娱乐", "content": "x"})
    assert k1 != k2


def test_old_int_entries_cleaned(tmp_path):
    p = tmp_path / "used.json"
    p.write_text(json.dumps(["天气||x", 140234151, "历史||y"]), encoding="utf-8")
    assert pool._load_used(p) == ["天气||x", "历史||y"]


def test_missing_file(tmp_path):
    assert pool._load_used(tmp_path / "nope.json") == []


def test_corrupt_file(tmp_path):
    p = tmp_path / "used.json"
    p.write_text("{broken", encoding="utf-8")
    assert pool._load_used(p) == []


def test_atomic_roundtrip(tmp_path):
    p = tmp_path / "used.json"
    pool._save_used(["a||b"], p)
    assert json.loads(p.read_text(encoding="utf-8")) == ["a||b"]
    assert os.listdir(tmp_path) == ["used.json"]


def test_write_failure_degrades_silently(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    pool._save_used(["a||b"], blocker / "used.json")  # 不应抛异常

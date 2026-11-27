import json
import os

from greetings import state


def test_json_roundtrip_no_tmp(tmp_path):
    p = tmp_path / "used.json"
    state.write_json_atomic(p, ["a||b"])
    assert json.loads(p.read_text(encoding="utf-8")) == ["a||b"]
    assert os.listdir(tmp_path) == ["used.json"]  # 无 tmp 残留


def test_json_non_ascii(tmp_path):
    p = tmp_path / "u.json"
    state.write_json_atomic(p, ["天气||晴"])
    assert "天气" in p.read_text(encoding="utf-8")


def test_text_roundtrip(tmp_path):
    p = tmp_path / "pool.txt"
    state.write_text_atomic(p, "天气|x\n")
    assert p.read_text(encoding="utf-8") == "天气|x\n"

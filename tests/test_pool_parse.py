from greetings import pool


def test_two_column():
    assert pool.parse_line("天气|北京25°C") == ("天气", None, "北京25°C")


def test_with_sub():
    assert pool.parse_line("热搜-科技|某AI发布") == ("热搜", "科技", "某AI发布")


def test_legacy_three_column():
    # 旧格式：时段|类别|内容（时段仅兼容）
    assert pool.parse_line("晚上|故事|从前有座山") == ("故事", None, "从前有座山")


def test_content_with_pipe():
    # 内容里的 | 不应拆丢（三列旧格式 join 回去）
    assert pool.parse_line("晚上|故事|a|b") == ("故事", None, "a|b")


def test_comment_and_blank():
    assert pool.parse_line("# 注释") is None
    assert pool.parse_line("") is None
    assert pool.parse_line("没有竖线") is None


def test_empty_parts_rejected():
    assert pool.parse_line("||") is None
    assert pool.parse_line("天气|") is None


def test_load_config_defaults():
    cfg = pool.load_config()
    assert "time_slots" in cfg
    assert "categories" in cfg
    assert "info_pack" in cfg
# Task 2 tests: external-first config loading
def test_load_config_external_first(tmp_path, monkeypatch):
    import json
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool-config.json").write_text(
        json.dumps({"time_slots": {}, "categories": {}, "info_pack": {"hour": 7}}),
        encoding="utf-8")
    assert pool.load_config()["info_pack"]["hour"] == 7


def test_load_config_falls_back_to_package(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    assert "info_pack" in pool.load_config()  # 外置不存在 → 包内
# Task 2 fix: fail-soft for load_config
def test_load_config_external_malformed_json(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool-config.json").write_text("{ not json", encoding="utf-8")
    assert pool.load_config() == {}


def test_load_config_explicit_missing_path(tmp_path):
    assert pool.load_config(str(tmp_path / "nope.json")) == {}

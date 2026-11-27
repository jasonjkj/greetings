from pathlib import Path

from greetings import paths


def test_greet_home_env(monkeypatch, tmp_path):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    assert paths.greet_home() == tmp_path


def test_greet_home_default(monkeypatch):
    monkeypatch.delenv("GREET_HOME", raising=False)
    assert paths.greet_home() == Path.home() / ".greetings"


def test_derived_paths(monkeypatch, tmp_path):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    assert paths.pool_path() == tmp_path / "references" / "pool.txt"
    assert paths.config_path() == tmp_path / "references" / "pool-config.json"
    assert paths.used_path() == tmp_path / "cron" / "chitchat-used.json"
    assert paths.registry_path() == tmp_path / "registry.json"

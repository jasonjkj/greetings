"""tests/test_cli_contract.py — CLI 入口契约守卫。

锁定 README §用法/CLI 与 §安装 的入口契约：
- console script `greetings` 绑定 `greetings.engine:main`（pyproject 声明，安装后生效）；
- 无参数 / `--help` 返回 0 并打印用法（含全部子命令）；
- `--list-atoms` 打印 7 个内置原子 + on/off 状态；
- `--config` 指定的外置配置被真正采纳（delivery 覆写生效）；
- 非法 `--now` fail-soft 回退（不抛、退出码 0）。

确定性 / 离线：`GREET_HOME` 一律指向 `tmp_path`，绝不碰 `~/.greetings`、绝不打网络。
"""

from __future__ import annotations

import json

import pytest
from importlib.metadata import entry_points

from greetings import engine

BUILTIN_IDS = [
    "greeting_pool",
    "info_pack",
    "souljournal",
    "category_deliver",
    "morning",
    "evening_todo",
    "health_check",
]


class FakeRNG:
    def __init__(self, val: float = 0.9):
        self.val = val

    def random(self) -> float:
        return self.val

    def choice(self, seq):
        return seq[0]

    def choices(self, seq, weights=None, k=1):
        return [seq[0]]

    def sample(self, seq, k):
        return sorted(seq[:k])


def test_console_script_entry_points_to_engine_main():
    """pyproject `[project.scripts] greetings = greetings.engine:main` 的真实投影。"""
    try:
        eps = entry_points(group="console_scripts")
    except TypeError:  # pragma: no cover - 旧 importlib.metadata
        eps = entry_points().get("console_scripts", [])
    match = [e for e in eps if e.name == "greetings"]
    if not match:
        pytest.skip("greetings 未安装（pip install -e . 后此测生效）")
    assert match[0].value == "greetings.engine:main"


def test_no_args_prints_help_and_returns_zero(capsys):
    rc = engine.main([])
    out = capsys.readouterr().out
    assert rc == 0
    assert "usage" in out.lower()


def test_help_exits_zero_and_lists_all_subcommands(capsys):
    with pytest.raises(SystemExit) as ei:
        engine.main(["--help"])
    assert ei.value.code == 0
    out = capsys.readouterr().out
    assert "usage" in out.lower()
    for flag in ("--cron", "--update", "--deliver", "--list-atoms", "--now", "--config"):
        assert flag in out, flag


def test_list_atoms_prints_builtin_ids_with_flags(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    rc = engine.main(["--list-atoms"])
    out = capsys.readouterr().out
    assert rc == 0
    ids = [ln.split()[0] for ln in out.splitlines() if ln.strip()]
    assert ids == BUILTIN_IDS
    # category_deliver 默认关闭（off），其余内置默认 on。
    assert " off" in out and " on" in out


def test_config_flag_is_honored(tmp_path, monkeypatch, capsys):
    """`--config` 指向的外置 delivery 覆写生效：11 点池子问候被关闭 → 无输出。"""
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    (tmp_path / "references").mkdir(parents=True, exist_ok=True)
    (tmp_path / "references" / "pool.txt").write_text("冷知识|人骨206块\n", encoding="utf-8")
    cfg = tmp_path / "custom-pool-config.json"
    cfg.write_text(
        json.dumps({"delivery": {"greetings": {"hours": []}, "info_pack": {"hour": 99}}}),
        encoding="utf-8",
    )
    rc = engine.main(
        ["--cron", "--now", "2026-10-15T11:00", "--config", str(cfg)],
        home=tmp_path,
        rng=FakeRNG(0.9),
    )
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_invalid_now_falls_back_fail_soft(tmp_path, monkeypatch, capsys):
    """非法 --now：回退当前时刻，退出码仍 0（不抛、不崩）。"""
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    rc = engine.main(["--cron", "--now", "not-a-date"], home=tmp_path, rng=FakeRNG(0.9))
    assert rc == 0
    capsys.readouterr()  # 清空，仅验退出码契约

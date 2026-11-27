"""tests/test_e2e.py — 端到端黑盒 e2e：走 CLI 级入口，验证主链路与输出契约。

黑盒策略：
- 进程外（真黑盒）：`python -m greetings <子命令>` 走 CLI 入口，`GREET_HOME`
  指向 `tmp_path` 临时数据根，断言退出码 0 与输出契约（MIRROR 标记 / ≤1800）。
- 进程内（可注入）：`greetings.engine.main(argv, home=...)` 仍走同一 argparse
  入口；用于注入确定性随机源与打桩网络（`net.http_get`），绝不打真实网络。

每测用 `tmp_path` 隔离，绝不触碰 `~/.greetings`。全程 fail-soft：任何非 0
退出码即失败。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from greetings import engine, net, render, slots as slots_mod

REPO_ROOT = Path(__file__).resolve().parent.parent
MARKER = render.MIRROR_SESSION_MARKER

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
    """确定性随机源：random() 恒返回 val，choices/choice/sample 取首项。"""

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


def _stub_slots(**over) -> slots_mod.Slots:
    """最小 Slots：默认尾巴全关、守卫放行、润色恒等，保证输出确定性。"""
    base = {
        "mood_prefix": lambda: "",
        "mood_tail": lambda: "",
        "poem_tail": lambda: "",
        "scenario_invite": lambda: ("", False),
        "llm_polish": lambda t: t,
        "should_send": lambda now, aid: True,
    }
    base.update(over)
    return slots_mod.Slots(**base)


def _write_pool(home, lines) -> None:
    ref = Path(home) / "references"
    ref.mkdir(parents=True, exist_ok=True)
    (ref / "pool.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_cli(args, home) -> subprocess.CompletedProcess:
    """进程外真黑盒：`python -m greetings`，GREET_HOME 指向 home。"""
    env = {**os.environ, "GREET_HOME": str(home)}
    return subprocess.run(
        [sys.executable, "-m", "greetings", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )


def _marker_body(out: str) -> str:
    """取 MIRROR 标记之前的正文（输出契约检查：正文 ≤1800 UTF-8 字节）。"""
    idx = out.rfind(MARKER)
    assert idx != -1, f"输出缺少 MIRROR 标记: {out!r}"
    return out[:idx]


def _assert_contract(out: str) -> None:
    """断言投递输出契约：非空、末尾 MIRROR 标记独占一行、正文 ≤1800 字节。"""
    assert out.strip(), "投递输出不应为空"
    assert out.rstrip("\n").endswith(MARKER)
    assert render.utf8_bytes(_marker_body(out)) <= 1800


# ── 进程外真黑盒（子进程走 console/模块入口）──────────────────────


def test_e2e_subprocess_list_atoms(tmp_path):
    p = _run_cli(["--list-atoms"], tmp_path)
    assert p.returncode == 0, p.stderr
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    assert [ln.split()[0] for ln in lines] == BUILTIN_IDS
    assert " on" in p.stdout and " off" in p.stdout  # category_deliver 默认 off


def test_e2e_subprocess_help_and_no_args(tmp_path):
    for args in (["--help"], []):
        p = _run_cli(args, tmp_path)
        assert p.returncode == 0, p.stderr
        assert "--cron" in p.stdout and "--list-atoms" in p.stdout


def test_e2e_subprocess_cron_morning_contract(tmp_path):
    p = _run_cli(["--cron", "--now", "2026-10-15T08:30"], tmp_path)
    assert p.returncode == 0, p.stderr
    _assert_contract(p.stdout)
    assert any(g in p.stdout for g in ("醒了", "早啊", "起了没"))


def test_e2e_subprocess_cron_empty_root_ok(tmp_path):
    # 空数据根：可能无输出（时点未命中/fail-soft），但退出码必须 0
    p = _run_cli(["--cron"], tmp_path)
    assert p.returncode == 0, p.stderr


def test_e2e_subprocess_deliver_souljournal(tmp_path):
    p = _run_cli(["--deliver", "souljournal"], tmp_path)
    assert p.returncode == 0, p.stderr
    _assert_contract(p.stdout)
    assert "晚上好" in p.stdout


# ── 进程内 CLI 级（可注入 rng / 打桩网络）─────────────────────────


def test_e2e_cron_pool_greeting_contract(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    _write_pool(tmp_path, ["冷知识|人骨一共206块"])
    rc = engine.main(
        ["--cron"], now=datetime(2026, 10, 15, 11, 0),
        rng=FakeRNG(0.9), home=tmp_path, slots=_stub_slots(),
    )
    out = capsys.readouterr().out
    assert rc == 0
    _assert_contract(out)
    assert "人骨一共206块" in out
    # picked 条目写回 used（去重状态）
    used = json.loads((tmp_path / "cron" / "chitchat-used.json").read_text(encoding="utf-8"))
    assert used == ["冷知识||人骨一共206块"]


def test_e2e_cron_truncates_utf8_to_1800(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    _write_pool(tmp_path, ["冷知识|" + "测" * 2000])
    rc = engine.main(
        ["--cron"], now=datetime(2026, 10, 15, 11, 0),
        rng=FakeRNG(0.9), home=tmp_path, slots=_stub_slots(),
    )
    out = capsys.readouterr().out
    assert rc == 0
    _assert_contract(out)
    body = _marker_body(out)
    # 多字节安全截断：可无损往返，不残留半个字符
    assert body.encode("utf-8").decode("utf-8") == body


def test_e2e_cron_info_pack_contract(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    _write_pool(tmp_path, ["热搜-社会|事故新闻", "AI|AI消息"])
    rc = engine.main(
        ["--cron"], now=datetime(2026, 10, 15, 9, 0),
        rng=FakeRNG(0.9), home=tmp_path,
        slots=_stub_slots(ending=lambda: []),
    )
    out = capsys.readouterr().out
    assert rc == 0
    _assert_contract(out)
    assert "事故新闻" in out and "AI消息" in out


def test_e2e_deliver_enabled_atom(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    rc = engine.main(
        ["--deliver", "morning"], now=datetime(2026, 10, 15, 8, 30),
        rng=FakeRNG(0.9), home=tmp_path, slots=_stub_slots(),
    )
    out = capsys.readouterr().out
    assert rc == 0
    _assert_contract(out)


def test_e2e_deliver_disabled_atom_silent(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    rc = engine.main(["--deliver", "category_deliver"], home=tmp_path)
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_e2e_deliver_unknown_atom_silent(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    rc = engine.main(["--deliver", "no_such_atom"], home=tmp_path)
    assert rc == 0
    assert capsys.readouterr().out == ""


def _net_stub(payloads: dict):
    """按 URL 子串分发的 http_get 打桩；未命中返回 None（fail-soft）。"""

    def _get(url, *a, **k):
        for key, txt in payloads.items():
            if key in (url or ""):
                return txt
        return None

    return _get


def test_e2e_update_stubs_network(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    payloads = {
        "open-meteo": json.dumps({
            "current": {"temperature_2m": 26.0, "weather_code": 0, "wind_speed_10m": 5.0},
            "daily": {"uv_index_max": [3.0]},
        }),
        "top.baidu.com": json.dumps({"data": {"cards": [{"content": [{"word": "iPhone 发布会"}]}]}}),
        "aihot": json.dumps({"items": [{"title": "AI 大事"}]}),
        "uselessfacts": json.dumps({"text": "A fact"}),
        "mymemory": json.dumps({"responseData": {"translatedText": "一条冷知识"}}),
        "history": json.dumps({"code": 200, "data": ["事件一", "事件二", "事件三", "事件四"]}),
    }
    monkeypatch.setattr(net, "http_get", _net_stub(payloads))
    rc = engine.main(
        ["--update"], home=tmp_path, now=datetime(2026, 10, 15, 9, 0),
        slots=_stub_slots(ending=lambda: ["查天气", "看热搜", "抽个签"]),
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "[update]" in out and "2026-10-15" in out

    pool_text = (tmp_path / "references" / "pool.txt").read_text(encoding="utf-8")
    assert "天气|北京26°C，晴" in pool_text
    assert "热搜-科技|iPhone 发布会" in pool_text
    assert "AI|AI 大事" in pool_text
    assert "历史|事件一" in pool_text
    assert "冷知识|一条冷知识" in pool_text

    snap = json.loads(
        (tmp_path / "data" / "snapshots" / "2026-10-15.json").read_text(encoding="utf-8")
    )
    assert snap["date"] == "2026-10-15"
    assert "weather" in snap and "hot_search" in snap and "ai_hot" in snap

    # reset used
    assert (tmp_path / "cron" / "chitchat-used.json").read_text(encoding="utf-8") == "[]"


def test_e2e_update_fail_soft_no_network(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    monkeypatch.setattr(net, "http_get", lambda *a, **k: None)
    rc = engine.main(
        ["--update"], home=tmp_path, now=datetime(2026, 10, 15, 9, 0),
        slots=_stub_slots(ending=lambda: []),
    )
    out = capsys.readouterr().out
    assert rc == 0 and "[update]" in out
    pool_text = (tmp_path / "references" / "pool.txt").read_text(encoding="utf-8")
    assert "# 静态内容" in pool_text and "# 动态内容" in pool_text
    assert (tmp_path / "data" / "snapshots" / "2026-10-15.json").exists()

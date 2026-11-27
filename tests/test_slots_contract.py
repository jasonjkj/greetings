"""tests/test_slots_contract.py — Slots 契约守卫（README §API/Slots 契约逐字段）。

为什么单独测：`Slots` 是引擎唯一的宿主耦合面（15 个 callable 字段），
宿主 `host_slots.make_slots()` 按字段名逐个装配。字段增删/改名会静默破坏宿主
接线（引擎照跑、能力悄悄失效）。本测把「字段集合 + 可调用性 + 中性缺省语义」
钉死一处；改契约必须同步改本测（并 bump version + 打 tag）。

确定性 / 离线：只断言 callable 与中性返回值，绝不触发网络；读写类槽用
`GREET_HOME=tmp_path` 隔离，绝不碰 `~/.greetings`。
"""

from __future__ import annotations

import dataclasses

from greetings.slots import Slots, default_slots

# README/AGENTS 承诺的完整宿主注入面（字段名即对外契约，增删改必须同步）。
SLOT_FIELDS = {
    "mood_prefix",
    "mood_tail",
    "poem_tail",
    "ending",
    "scenario_invite",
    "llm_polish",
    "llm_generate",
    "should_send",
    "divination_roll",
    "profession_rec",
    "todo_items",
    "nickname",
    "mood_state",
    "cron_health",
    "morning_image",
}


def _names() -> set[str]:
    return {f.name for f in dataclasses.fields(Slots)}


def test_slot_field_set_is_exactly_documented():
    assert _names() == SLOT_FIELDS


def test_slot_count_is_15():
    assert len(dataclasses.fields(Slots)) == 15


def test_bare_slots_all_fields_callable():
    s = Slots()
    for name in SLOT_FIELDS:
        assert callable(getattr(s, name)), name


def test_default_slots_returns_slots_with_all_fields_callable(tmp_path, monkeypatch):
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    s = default_slots()
    assert isinstance(s, Slots)
    for name in SLOT_FIELDS:
        assert callable(getattr(s, name)), name


def test_neutral_defaults_match_documented_semantics(tmp_path, monkeypatch):
    """中性缺省（README 表）：守卫放行 / 润色恒等 / 邀约不中 / 抽签空 / 生图空。"""
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    s = default_slots()
    assert s.mood_prefix() == ""
    assert s.scenario_invite() == ("", False)
    assert s.llm_polish("原文") == "原文"
    assert s.llm_generate([{"role": "user", "content": "hi"}]) is None
    assert s.should_send(None, "any") is True
    assert s.divination_roll() is None
    assert s.profession_rec(["节日"], 3) == []
    assert s.todo_items() == []
    assert s.nickname() == ""
    assert s.mood_state() == {"mood": "默认", "emoji": ""}
    assert s.cron_health() == []
    assert s.morning_image() is None


def test_should_send_accepts_now_and_atom_id_signature():
    """契约：(now, atom_id) -> bool；宿主按 atom_id 前缀分派守卫语义。"""
    s = default_slots()
    assert s.should_send(None, None) is True
    assert s.should_send("now", "active:600") is True
    assert s.should_send("now", "scene_active") is True


def test_llm_polish_is_text_in_text_out():
    s = default_slots()
    assert s.llm_polish("保留这段原样") == "保留这段原样"


def test_mood_state_shape(tmp_path, monkeypatch):
    """mood_state 契约：dict，至少含 mood/emoji 两键（早安/晚安锚点消费）。"""
    monkeypatch.setenv("GREET_HOME", str(tmp_path))
    st = default_slots().mood_state()
    assert isinstance(st, dict) and "mood" in st and "emoji" in st

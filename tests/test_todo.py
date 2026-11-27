from greetings import todo


def test_parse_three_prios(tmp_path):
    text = (
        "# 待办\n## 🔴 今天\n- [ ] [a1] 交季度报告 (added: 2026-10-01)\n"
        "## 🟢 以后\n- [ ] [c1] 整理相册备份 (added: 2026-10-02)\n"
        "## 无标记\n- [ ] [x] 不该进 (added: 2026-10-02)\n"
    )
    items = todo.parse_todo(text)
    assert [i["id"] for i in items] == ["a1", "c1"]
    assert items[0]["prio"] == "high" and items[1]["prio"] == "low"


def test_load_missing_returns_empty(tmp_path):
    assert todo.load_todo(tmp_path / "nope.md") == []


def test_readable_gate():
    assert todo.readable("这是个足够长的待办内容") == "这是个足够长的待办内容"
    assert todo.readable("短") is None

from greetings import templates


def test_defaults_present(tmp_path):
    t = templates.load_templates(tmp_path)
    assert t["morning"]["block_labels"]["weather"] == "天气"
    assert "{n}" in t["evening_todo"]["header"]


def test_external_override(tmp_path):
    import json
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "templates.json").write_text(
        json.dumps({"evening_todo": {"header": "自定义 {n} 条"}}), encoding="utf-8")
    assert templates.load_templates(tmp_path)["evening_todo"]["header"] == "自定义 {n} 条"

from greetings import render


def test_format_info_pack_three_part():
    out = render.format_info_pack(
        [("时政", "头条A"), ("综合", "头条B")], [("", "AI热点C")],
        "开场句", "收尾句")
    assert "开场句" in out
    assert "收尾句" in out
    assert "📰 热搜 Top2" in out
    assert "1. [时政] 头条A" in out  # 小类标注
    assert "2. 头条B" in out            # 综合不标
    assert "🤖 AI 热点" in out
    assert "1. AI热点C" in out


def test_format_info_pack_no_hot():
    out = render.format_info_pack([], [("", "X")], "开", "收")
    assert "热搜" not in out
    assert "🤖 AI 热点" in out


def test_build_text_unregistered_passthrough():
    out = render.build_text({"big": "故事", "sub": None, "content": "从前有座山"})
    assert out == "从前有座山"


def test_build_text_ai_list_mode():
    out = render.build_text({"big": "AI", "_ai_titles": ["a", "b"]})
    assert "1. a" in out
    assert "2. b" in out


def test_build_text_registered_formatter():
    out = render.build_text({"big": "冷知识", "sub": None, "content": "人的骨头有206块"})
    assert "每天一个冷知识" in out


def test_mirror_marker():
    assert render.MIRROR_SESSION_MARKER == "[MIRROR_SESSION:1]"


def test_formatters_registry_covers_old_categories():
    for cat in ("天气", "热搜", "AI", "黄历", "节日", "星座", "生图", "冷知识", "历史"):
        assert cat in render.FORMATTERS
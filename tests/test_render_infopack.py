from greetings import render


def _pool(tmp_path, lines):
    p = tmp_path / "pool.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _cfg_info():
    return {"info_pack": {"enabled": True, "hot_limit": 5, "ai_limit": 5},
            "categories": {"热搜": {"fixed": True}, "AI": {"fixed": True}}}


def test_collect_fixed_limits(tmp_path):
    p = _pool(tmp_path, [f"热搜-时政|hot{i}" for i in range(6)] + [f"AI|ai{i}" for i in range(5)])
    hot, ai = render.collect_fixed(_cfg_info(), hot_limit=3, ai_limit=2, pool_path=p)
    assert len(hot) == 3
    assert hot[0] == ("时政", "hot0")
    assert len(ai) == 2


def test_build_info_pack(tmp_path):
    p = _pool(tmp_path, ["热搜-社会|事故新闻", "AI|AI消息"])
    out = render.build_info_pack(_cfg_info(), pool_path=p, closing_fn=lambda: "收尾句", opener="开场句")
    assert "事故新闻" in out
    assert "AI消息" in out
    assert "收尾句" in out
    assert "开场句" in out


def test_build_info_pack_empty_returns_none(tmp_path):
    p = _pool(tmp_path, ["冷知识|x"])
    cfg = {"info_pack": {"enabled": True}, "categories": {}}
    assert render.build_info_pack(cfg, pool_path=p) is None


def test_build_info_pack_disabled(tmp_path):
    p = _pool(tmp_path, ["热搜|x"])
    assert render.build_info_pack({"info_pack": {"enabled": False}}, pool_path=p) is None


class _SlotStub:
    def __init__(self, divination=None, ending_k=None, mood_tail=None):
        self._d = divination
        self._e = ending_k
        self._m = mood_tail

    def divination_roll(self):
        if self._d is None:
            return None
        if callable(self._d):
            return self._d()
        return self._d

    def ending(self):
        if self._e is None:
            return []
        if callable(self._e):
            return self._e()
        return self._e

    def mood_tail(self):
        if self._m is None:
            return ""
        if callable(self._m):
            return self._m()
        return self._m


def test_compose_ending_mood_hit():
    s = _SlotStub(mood_tail="\n\n今天心情怎么样？")
    text, hit = render.compose_ending(s)
    assert hit
    assert "今天心情怎么样？" in text


def test_compose_ending_divination_and_teasers():
    s = _SlotStub(divination={"ok": True, "sign": "上签"}, ending_k=["查天气", "抽个签"])
    text, hit = render.compose_ending(s)
    assert "今日一签：上签" in text
    assert "查天气｜抽个签" in text
    assert not hit


def test_compose_ending_fail_soft():
    s = _SlotStub(divination=lambda: (_ for _ in ()).throw(RuntimeError("no store")))
    text, hit = render.compose_ending(s)
    assert not hit
    assert text == ""  # 全部失败不炸
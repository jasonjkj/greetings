from greetings import llm


def test_chat_success(monkeypatch):
    class _R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        @property
        def status(self):
            return 200

        def read(self):
            return '{"choices":[{"message":{"content":"润色后"}}]}'.encode("utf-8")

    def _post(req, data, timeout):
        return _R()

    monkeypatch.setattr("urllib.request.urlopen", _post)
    out = llm.chat([{"role": "user", "content": "hi"}],
                   base_url="https://llm.example", api_key_env="K", model="m")
    assert out == "润色后"


def test_chat_non200_returns_none(monkeypatch):
    class _R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        @property
        def status(self):
            return 500

        def read(self):
            return b""

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: _R())
    assert llm.chat([], base_url="https://x", api_key_env="K", model="m") is None


def test_chat_exception_returns_none(monkeypatch):
    def _boom(*a, **k):
        raise OSError("net down")

    monkeypatch.setattr("urllib.request.urlopen", _boom)
    assert llm.chat([], base_url="https://x", api_key_env="K", model="m") is None


def test_auto_polish_unconfigured_identity(monkeypatch):
    monkeypatch.delenv("GREETINGS_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("GREETINGS_LLM_API_KEY_ENV", raising=False)
    monkeypatch.delenv("GREETINGS_LLM_MODEL", raising=False)
    fn = llm.auto_polish_slots()
    assert fn("原文") == "原文"

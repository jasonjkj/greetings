import gzip

from greetings import net


def test_http_get_success(monkeypatch):
    class _R:
        def read(self):
            return "北京".encode("utf-8")

        def __exit__(self, *a):
            return False

        def __enter__(self):
            return self

        @property
        def status(self):
            return 200

    def _open(req, timeout):
        return _R()

    monkeypatch.setattr("urllib.request.urlopen", _open)
    assert net.http_get("https://x") == "北京"


def test_http_get_non200_returns_none(monkeypatch):
    class _R:
        def read(self):
            return b""

        def __exit__(self, *a):
            return False

        def __enter__(self):
            return self

        @property
        def status(self):
            return 404

    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: _R())
    assert net.http_get("https://x") is None


def test_http_get_exception_returns_none(monkeypatch):
    def _boom(req, timeout):
        raise OSError("net down")

    monkeypatch.setattr("urllib.request.urlopen", _boom)
    assert net.http_get("https://x") is None


def test_http_get_gzip_requested_and_decoded(monkeypatch):
    """上游（AIHOT）只发压缩内容：必须声明 gzip 并解压响应。"""
    seen = {}

    class _R:
        headers = {"Content-Encoding": "gzip"}

        def read(self):
            return gzip.compress("北京".encode("utf-8"))

        def __exit__(self, *a):
            return False

        def __enter__(self):
            return self

        @property
        def status(self):
            return 200

    def _open(req, timeout):
        seen["accept_encoding"] = req.get_header("Accept-encoding")
        return _R()

    monkeypatch.setattr("urllib.request.urlopen", _open)
    assert net.http_get("https://x") == "北京"
    assert seen["accept_encoding"] == "gzip"


def test_http_get_retries(monkeypatch):
    calls = []

    def _flaky(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise OSError("flaky")

        class _R:
            def read(self):
                return b"ok"

            def __exit__(self, *a):
                return False

            def __enter__(self):
                return self

            @property
            def status(self):
                return 200

        return _R()

    monkeypatch.setattr("urllib.request.urlopen", _flaky)
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert net.http_get("https://x", retries=3) == "ok"
    assert len(calls) == 3

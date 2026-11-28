from contextlib import contextmanager
from unittest.mock import patch

import pytest

from app.services.gdelt.article_fetch_service import (
    ArticleFetchError,
    GdeltArticleFetchService,
)


def public_dns(*args, **kwargs):
    return [
        (None, None, None, None, ("93.184.216.34", 443))
    ]


def test_accepts_public_https_publisher_url(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    result = GdeltArticleFetchService._validate_url(
        "https://example.com/article/1",
        expected_source_domain="example.com",
    )

    assert result == "https://example.com/article/1"


def test_rejects_localhost():
    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "http://localhost/article"
        )

    assert error.value.code == "BLOCKED_HOST"


def test_rejects_private_ip_literal():
    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "http://192.168.1.10/article"
        )

    assert error.value.code == "BLOCKED_IP"


def test_rejects_dns_resolution_to_private_ip(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, None, ("93.184.216.34", 443)),
            (None, None, None, None, ("10.0.0.5", 443)),
        ],
    )

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://example.com/article"
        )

    assert error.value.code == "BLOCKED_IP"


def test_rejects_non_standard_port(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://example.com:8443/article"
        )

    assert error.value.code == "BLOCKED_PORT"


def test_rejects_embedded_credentials():
    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://user:password@example.com/article"
        )

    assert error.value.code == "INVALID_URL"


def test_rejects_source_domain_mismatch(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://example.com.attacker.test/article",
            expected_source_domain="example.com",
        )

    assert error.value.code == "SOURCE_DOMAIN_MISMATCH"


def test_rejects_oversized_url():
    url = "https://example.com/" + ("a" * 2100)

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(url)

    assert error.value.code == "INVALID_URL"


def test_rejects_unsupported_scheme():
    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "file:///etc/passwd"
        )

    assert error.value.code == "UNSUPPORTED_SCHEME"


class FakeResponse:
    def __init__(self, status_code, headers, body=b""):
        self.status_code = status_code
        self.headers = headers
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def iter_bytes(self):
        yield self.body


class FakeClient:
    def __init__(self, responses, **kwargs):
        self.responses = list(responses)
        self.requested_urls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def stream(self, method, url, **kwargs):
        self.requested_urls.append(url)
        return self.responses.pop(0)


def test_records_actual_final_redirect_url(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    redirect = FakeResponse(
        302,
        {"location": "https://cdn.example.net/final-article"},
    )

    final = FakeResponse(
        200,
        {"content-type": "text/html; charset=utf-8"},
        b"<html>safe article</html>",
    )

    fake_client = FakeClient([redirect, final])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: fake_client,
    )

    service = GdeltArticleFetchService(repository=None)

    body, content_type, status, final_url = service._fetch_html(
        "https://example.com/article"
    )

    assert status == 200
    assert body == b"<html>safe article</html>"
    assert content_type.startswith("text/html")
    assert final_url == "https://cdn.example.net/final-article"
    assert len(fake_client.requested_urls) == 2


def test_blocks_private_ip_redirect_before_second_request(monkeypatch):
    def controlled_dns(host, *args, **kwargs):
        if host == "example.com":
            address = "93.184.216.34"
        else:
            address = "127.0.0.1"

        return [
            (None, None, None, None, (address, 443))
        ]

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        controlled_dns,
    )

    redirect = FakeResponse(
        302,
        {"location": "http://127.0.0.1:80/internal"},
    )

    fake_client = FakeClient([redirect])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: fake_client,
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html("https://example.com/article")

    assert error.value.code == "BLOCKED_IP"
    assert len(fake_client.requested_urls) == 1



# SECURITY BATCH 3: PUBLISHER REDIRECT DOMAIN TESTS

class _Batch3Response:
    def __init__(self, status_code, headers=None, body=b"<html>valid article content</html>"):
        self.status_code = status_code
        self.headers = headers or {}
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def iter_bytes(self):
        yield self.body


class _Batch3Client:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requested_urls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def stream(self, method, url, **kwargs):
        self.requested_urls.append(url)
        return self.responses.pop(0)


def _batch3_prepare_redirect_client(monkeypatch, responses):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, None, ("93.184.216.34", 443))
        ],
    )

    client = _Batch3Client(responses)

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: client,
    )

    return client


def test_allows_redirect_to_publisher_subdomain(monkeypatch):
    client = _batch3_prepare_redirect_client(
        monkeypatch,
        [
            _Batch3Response(
                301,
                {"location": "https://www.example.com/article"},
            ),
            _Batch3Response(
                200,
                {"content-type": "text/html; charset=utf-8"},
            ),
        ],
    )

    service = GdeltArticleFetchService(repository=None)

    body, content_type, status, final_url = service._fetch_html(
        "https://example.com/article",
        expected_source_domain="example.com",
    )

    assert status == 200
    assert final_url == "https://www.example.com/article"
    assert len(client.requested_urls) == 2


def test_blocks_redirect_to_unrelated_domain(monkeypatch):
    client = _batch3_prepare_redirect_client(
        monkeypatch,
        [
            _Batch3Response(
                302,
                {"location": "https://unrelated.test/article"},
            ),
            _Batch3Response(200, {"content-type": "text/html"}),
        ],
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html(
            "https://example.com/article",
            expected_source_domain="example.com",
        )

    assert error.value.code == "SOURCE_DOMAIN_MISMATCH"
    assert len(client.requested_urls) == 1


def test_blocks_redirect_to_lookalike_domain(monkeypatch):
    client = _batch3_prepare_redirect_client(
        monkeypatch,
        [
            _Batch3Response(
                302,
                {"location": "https://example.com.attacker.test/article"},
            ),
            _Batch3Response(200, {"content-type": "text/html"}),
        ],
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html(
            "https://example.com/article",
            expected_source_domain="example.com",
        )

    assert error.value.code == "SOURCE_DOMAIN_MISMATCH"
    assert len(client.requested_urls) == 1


# SECURITY BATCH 4: HTTPS DOWNGRADE AND ERROR LOGGING

def test_blocks_https_to_http_redirect_before_second_request(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    redirect = FakeResponse(
        302,
        {"location": "http://example.com/insecure-article"},
    )
    fake_client = FakeClient([redirect])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: fake_client,
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html("https://example.com/article")

    assert error.value.code == "INSECURE_REDIRECT"
    assert len(fake_client.requested_urls) == 1
    assert fake_client.requested_urls[0] == "https://example.com/article"


def test_logs_unexpected_article_processing_error(monkeypatch, caplog):
    class RecordingRepository:
        def __init__(self):
            self.saved_result = None

        def save_content(self, result):
            self.saved_result = result

    repository = RecordingRepository()
    service = GdeltArticleFetchService(repository=repository)

    monkeypatch.setattr(
        service,
        "_validate_url",
        lambda url, **kwargs: url,
    )
    monkeypatch.setattr(
        service,
        "_fetch_html",
        lambda url, **kwargs: (
            b"<html>test article content</html>",
            "text/html",
            200,
            url,
        ),
    )

    def fail_extraction(*args, **kwargs):
        raise RuntimeError("test-only internal failure")

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.trafilatura.extract",
        fail_extraction,
    )

    caplog.set_level(
        "ERROR",
        logger="app.services.gdelt.article_fetch_service",
    )

    result = service.fetch_article({
        "article_id": "article-logging-test",
        "canonical_url": "https://example.com/article",
        "source_domain": "example.com",
    })

    assert result["error_code"] == "UNEXPECTED_ERROR"
    assert result["error_message"] == "Unexpected article processing error."
    assert repository.saved_result == result

    assert "Unexpected article processing error" in caplog.text
    assert "article-logging-test" in caplog.text
    assert "test-only internal failure" in caplog.text


# OVERALL FETCH DEADLINE REGRESSION TESTS

def test_fetch_html_enforces_overall_deadline_during_streaming(monkeypatch):
    clock = {"now": 0.0}

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.monotonic",
        lambda: clock["now"],
    )
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    class SlowResponse(FakeResponse):
        def iter_bytes(self):
            clock["now"] = 46.0
            yield self.body

    client = FakeClient([
        SlowResponse(
            200,
            {"content-type": "text/html"},
            b"<html>slow response</html>",
        )
    ])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: client,
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html("https://example.com/article")

    assert error.value.code == "FETCH_TIMEOUT"
    assert len(client.requested_urls) == 1


def test_fetch_html_does_not_reset_deadline_for_redirects(monkeypatch):
    clock = {"now": 0.0}

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.monotonic",
        lambda: clock["now"],
    )
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    redirect = FakeResponse(
        302,
        {"location": "https://example.com/next"},
    )

    class ExpiringRedirectClient(FakeClient):
        def stream(self, method, url, **kwargs):
            response = super().stream(method, url, **kwargs)
            clock["now"] = 46.0
            return response

    client = ExpiringRedirectClient([redirect])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: client,
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html("https://example.com/article")

    assert error.value.code == "FETCH_TIMEOUT"
    assert len(client.requested_urls) == 1


def test_fetch_html_caps_request_timeouts_to_remaining_budget(monkeypatch):
    clock = {"now": 0.0}

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.monotonic",
        lambda: clock["now"],
    )

    def advancing_dns(*args, **kwargs):
        clock["now"] += 20.0
        return public_dns(*args, **kwargs)

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        advancing_dns,
    )

    class TimeoutRecordingClient(FakeClient):
        def stream(self, method, url, **kwargs):
            self.request_timeout = kwargs["timeout"]
            return super().stream(method, url, **kwargs)

    client = TimeoutRecordingClient([
        FakeResponse(
            200,
            {"content-type": "text/html"},
            b"<html>valid article</html>",
        )
    ])

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        lambda **kwargs: client,
    )

    service = GdeltArticleFetchService(repository=None)

    body, content_type, status, final_url = service._fetch_html(
        "https://example.com/article"
    )

    assert status == 200
    assert body == b"<html>valid article</html>"
    assert final_url == "https://example.com/article"

    # Two DNS operations consumed 40 seconds of the original 45-second budget.
    assert client.request_timeout.connect == pytest.approx(5.0)
    assert client.request_timeout.read == pytest.approx(5.0)
    assert client.request_timeout.write == pytest.approx(5.0)
    assert client.request_timeout.pool == pytest.approx(5.0)


def test_fetch_article_returns_fetch_timeout_when_extraction_exceeds_deadline(
    monkeypatch,
):
    clock = {"now": 0.0}

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.monotonic",
        lambda: clock["now"],
    )

    class RecordingRepository:
        def __init__(self):
            self.saved_result = None

        def save_content(self, result):
            self.saved_result = result

    repository = RecordingRepository()
    service = GdeltArticleFetchService(repository=repository)

    monkeypatch.setattr(
        service,
        "_validate_url",
        lambda url, **kwargs: url,
    )

    def fake_fetch_html(url, **kwargs):
        clock["now"] = 44.0
        return (
            b"<html>valid article body</html>",
            "text/html",
            200,
            url,
        )

    monkeypatch.setattr(service, "_fetch_html", fake_fetch_html)

    def slow_extraction(*args, **kwargs):
        clock["now"] = 46.0
        return "A sufficiently long extracted article body. " * 10

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.trafilatura.extract",
        slow_extraction,
    )

    result = service.fetch_article({
        "article_id": "article-deadline-test",
        "canonical_url": "https://example.com/article",
        "source_domain": "example.com",
    })

    assert result["fetch_status"] == "FETCH_FAILED"
    assert result["error_code"] == "FETCH_TIMEOUT"
    assert repository.saved_result == result

# ADDITIONAL SECURITY REGRESSION TESTS

def test_redirect_url_validation_receives_original_deadline(monkeypatch):
    from app.services.gdelt import article_fetch_service as fetch_module

    validation_deadlines = []

    def recording_validate(
        cls,
        url,
        expected_source_domain=None,
        deadline=None,
    ):
        validation_deadlines.append(deadline)
        return url

    def fake_resolve(cls, url, deadline=None):
        return "example.com", ("8.8.8.8",)

    monkeypatch.setattr(
        GdeltArticleFetchService,
        "_validate_url",
        classmethod(recording_validate),
    )
    monkeypatch.setattr(
        GdeltArticleFetchService,
        "_resolve_connection_addresses",
        classmethod(fake_resolve),
    )

    redirect = FakeResponse(
        302,
        {"location": "https://example.com/next"},
    )
    final = FakeResponse(
        200,
        {"content-type": "text/html"},
        b"<html>Publisher article content for deadline testing</html>",
    )

    client = FakeClient([redirect, final])

    monkeypatch.setattr(
        fetch_module.httpx,
        "Client",
        lambda **kwargs: client,
    )

    service = GdeltArticleFetchService(repository=None)

    body, content_type, status, final_url = service._fetch_html(
        "https://example.com/article"
    )

    assert status == 200
    assert final_url == "https://example.com/next"
    assert body
    assert len(validation_deadlines) == 3

    original_deadline = validation_deadlines[0]
    assert original_deadline is not None
    assert validation_deadlines[1] == original_deadline
    assert validation_deadlines[2] == original_deadline


def test_validate_url_rejects_more_than_32_dns_addresses(monkeypatch):
    def excessive_public_dns(*args, **kwargs):
        return [
            (None, None, None, None, (f"8.8.8.{index}", 443))
            for index in range(1, 34)
        ]

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        excessive_public_dns,
    )

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://many-addresses.example/article"
        )

    assert error.value.code == "DNS_ERROR"

def test_rejects_empty_userinfo():
    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._validate_url(
            "https://@example.com/article"
        )

    assert error.value.code == "INVALID_URL"

def test_rejects_compressed_response_before_body_read(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        public_dns,
    )

    class UnreadableResponse(FakeResponse):
        def iter_bytes(self):
            raise AssertionError(
                "Compressed response body must not be read."
            )

    response = UnreadableResponse(
        200,
        {
            "content-type": "text/html",
            "content-encoding": "gzip",
        },
        b"compressed-payload",
    )

    fake_client = FakeClient([response])
    client_options = {}

    def make_client(**kwargs):
        client_options.update(kwargs)
        return fake_client

    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.httpx.Client",
        make_client,
    )

    service = GdeltArticleFetchService(repository=None)

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html("https://example.com/article")

    assert error.value.code == "UNSUPPORTED_CONTENT_ENCODING"
    assert client_options["headers"]["Accept-Encoding"] == "identity"

from __future__ import annotations

from urllib.parse import urlparse

import httpcore
import httpx
import pytest

from app.services.gdelt import article_fetch_service as fetch_module
from app.services.gdelt.article_fetch_service import (
    ArticleFetchError,
    GdeltArticleFetchService,
)
from app.services.gdelt.pinned_http_transport import (
    PinnedHTTPTransport,
    PinnedNetworkBackend,
)


class FakeNetworkStream:
    """
    Deterministic HTTPCore NetworkStream.

    No sockets or external network requests are used.
    """

    def __init__(self, response: bytes):
        self.response = bytearray(response)
        self.written = bytearray()
        self.closed = False
        self.tls_started = False
        self.server_hostname = None

    def read(self, max_bytes: int, timeout=None) -> bytes:
        if not self.response:
            return b""

        chunk = bytes(self.response[:max_bytes])
        del self.response[:max_bytes]
        return chunk

    def write(self, buffer, timeout=None) -> None:
        self.written.extend(buffer)

    def close(self) -> None:
        self.closed = True

    def start_tls(
        self,
        ssl_context,
        server_hostname=None,
        timeout=None,
        **kwargs,
    ):
        self.tls_started = True
        self.server_hostname = server_hostname
        return self

    def get_extra_info(self, info):
        return None


class FakeNetworkDelegate:
    def __init__(self, responses):
        self.responses = list(responses)
        self.connections = []

    def connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        if not self.responses:
            raise AssertionError("Unexpected TCP connection.")

        stream = self.responses.pop(0)

        self.connections.append({
            "host": host,
            "port": port,
            "stream": stream,
        })

        return stream

    def sleep(self, seconds):
        return None


def make_response(
    status=200,
    body=b"hello world",
    headers=None,
):
    response_headers = [
        (b"Content-Length", str(len(body)).encode("ascii")),
        (b"Connection", b"close"),
    ]

    if headers:
        response_headers.extend(headers)

    reason = {
        200: b"OK",
        302: b"Found",
    }.get(status, b"Response")

    header_bytes = b"".join(
        name + b": " + value + b"\r\n"
        for name, value in response_headers
    )

    return (
        b"HTTP/1.1 "
        + str(status).encode("ascii")
        + b" "
        + reason
        + b"\r\n"
        + header_bytes
        + b"\r\n"
        + body
    )


def test_real_httpx_transport_uses_pinned_ip_and_preserves_host():
    stream = FakeNetworkStream(make_response())
    delegate = FakeNetworkDelegate([stream])

    backend = PinnedNetworkBackend(delegate=delegate)
    backend.set_host_addresses(
        "example.com",
        ["93.184.216.34"],
    )

    transport = PinnedHTTPTransport(backend)

    with httpx.Client(
        transport=transport,
        trust_env=False,
        timeout=5.0,
    ) as client:
        response = client.get("http://example.com/article")

        assert response.status_code == 200
        assert response.content == b"hello world"

    assert len(delegate.connections) == 1

    connection = delegate.connections[0]

    # TCP destination must be the pinned numeric address.
    assert connection["host"] == "93.184.216.34"
    assert connection["port"] == 80

    # HTTP origin must retain the original hostname.
    assert b"host: example.com" in bytes(stream.written).lower()

    # Client/transport cleanup must close the stream.
    assert stream.closed is True


def test_https_transport_preserves_original_tls_server_hostname():
    stream = FakeNetworkStream(make_response())
    delegate = FakeNetworkDelegate([stream])

    backend = PinnedNetworkBackend(delegate=delegate)
    backend.set_host_addresses(
        "publisher.example",
        ["93.184.216.34"],
    )

    transport = PinnedHTTPTransport(backend)

    with httpx.Client(
        transport=transport,
        trust_env=False,
        timeout=5.0,
    ) as client:
        response = client.get(
            "https://publisher.example/article"
        )

        assert response.status_code == 200
        assert response.content == b"hello world"

    assert delegate.connections[0]["host"] == "93.184.216.34"
    assert delegate.connections[0]["port"] == 443

    # HTTPCore must use the original hostname for TLS SNI.
    assert stream.tls_started is True

    server_hostname = stream.server_hostname

    if isinstance(server_hostname, bytes):
        server_hostname = server_hostname.decode("ascii")

    assert server_hostname == "publisher.example"


def test_transport_fails_closed_without_registered_pinned_address():
    stream = FakeNetworkStream(make_response())
    delegate = FakeNetworkDelegate([stream])

    backend = PinnedNetworkBackend(delegate=delegate)
    transport = PinnedHTTPTransport(backend)

    with httpx.Client(
        transport=transport,
        trust_env=False,
        timeout=5.0,
    ) as client:
        with pytest.raises(httpx.NetworkError):
            client.get("http://example.com/article")

    assert delegate.connections == []
    assert delegate.responses == [stream]
    assert stream.closed is False


def configure_service_test(
    monkeypatch,
    delegate,
    dns_addresses,
):
    # Use the actual production transport and pinning backend,
    # with a deterministic fake TCP delegate.
    monkeypatch.setattr(
        fetch_module,
        "PinnedNetworkBackend",
        lambda: PinnedNetworkBackend(delegate=delegate),
    )

    def fake_getaddrinfo(host, port, type=None):
        address = dns_addresses.get(
            host,
            "93.184.216.34",
        )

        return [
            (
                None,
                None,
                None,
                None,
                (address, port),
            )
        ]

    monkeypatch.setattr(
        fetch_module.socket,
        "getaddrinfo",
        fake_getaddrinfo,
    )

    return GdeltArticleFetchService(repository=object())


def test_service_redirect_revalidates_and_pins_each_subdomain(
    monkeypatch,
):
    first_stream = FakeNetworkStream(
        make_response(
            status=302,
            body=b"",
            headers=[
                (
                    b"Location",
                    b"https://www.publisher.example/story",
                )
            ],
        )
    )

    second_stream = FakeNetworkStream(
        make_response(
            status=200,
            body=b"<html>publisher article content</html>",
            headers=[
                (b"Content-Type", b"text/html; charset=utf-8")
            ],
        )
    )

    delegate = FakeNetworkDelegate(
        [first_stream, second_stream]
    )

    service = configure_service_test(
        monkeypatch,
        delegate,
        {
            "publisher.example": "93.184.216.34",
            "www.publisher.example": "93.184.216.35",
        },
    )

    html, content_type, status, final_url = service._fetch_html(
        "https://publisher.example/article",
        expected_source_domain="publisher.example",
    )

    assert status == 200
    assert html == b"<html>publisher article content</html>"
    assert content_type.startswith("text/html")
    assert final_url == "https://www.publisher.example/story"

    # Each hostname must use its independently resolved IP.
    assert [
        connection["host"]
        for connection in delegate.connections
    ] == [
        "93.184.216.34",
        "93.184.216.35",
    ]

    assert [
        connection["port"]
        for connection in delegate.connections
    ] == [443, 443]


def test_service_blocks_unrelated_redirect_before_second_connection(
    monkeypatch,
):
    first_stream = FakeNetworkStream(
        make_response(
            status=302,
            body=b"",
            headers=[
                (
                    b"Location",
                    b"https://attacker.example/collect",
                )
            ],
        )
    )

    delegate = FakeNetworkDelegate([first_stream])

    service = configure_service_test(
        monkeypatch,
        delegate,
        {
            "publisher.example": "93.184.216.34",
        },
    )

    with pytest.raises(ArticleFetchError) as error:
        service._fetch_html(
            "https://publisher.example/article",
            expected_source_domain="publisher.example",
        )

    assert error.value.code == "SOURCE_DOMAIN_MISMATCH"

    # No connection to the unrelated redirect destination.
    assert len(delegate.connections) == 1
    assert delegate.connections[0]["host"] == "93.184.216.34"

def test_pinned_response_stream_translates_httpcore_errors():
    import httpcore
    import httpx
    import pytest

    from app.services.gdelt.pinned_http_transport import (
        _PinnedResponseStream,
    )

    cases = [
        ("timeout", httpx.TimeoutException),
        ("network", httpx.NetworkError),
        ("protocol", httpx.ProtocolError),
    ]

    for error_kind, expected_exception in cases:
        if error_kind == "timeout":
            core_error = httpcore.ReadTimeout("simulated read timeout")
        elif error_kind == "network":
            core_error = httpcore.ReadError("simulated read failure")
        else:
            core_error = httpcore.RemoteProtocolError(
                "simulated protocol failure"
            )

        class FailingStream:
            def __iter__(self):
                raise core_error

            def close(self):
                pass

        request = httpx.Request("GET", "https://example.com/article")
        wrapped = _PinnedResponseStream(FailingStream(), request=request)

        with pytest.raises(expected_exception) as error:
            list(wrapped)

        assert error.value.request is request
        assert error.value.__cause__ is core_error

def test_pinned_response_stream_translates_close_errors():
    import httpcore
    import httpx
    import pytest

    from app.services.gdelt.pinned_http_transport import (
        _PinnedResponseStream,
    )

    core_error = httpcore.ReadError("simulated close failure")

    class FailingCloseStream:
        def __iter__(self):
            return iter(())

        def close(self):
            raise core_error

    request = httpx.Request("GET", "https://example.com/article")
    wrapped = _PinnedResponseStream(
        FailingCloseStream(),
        request=request,
    )

    with pytest.raises(httpx.NetworkError) as error:
        wrapped.close()

    assert error.value.request is request
    assert error.value.__cause__ is core_error

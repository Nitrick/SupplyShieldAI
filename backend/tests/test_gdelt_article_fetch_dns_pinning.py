import httpcore
import pytest

from app.services.gdelt.article_fetch_service import (
    ArticleFetchError,
    GdeltArticleFetchService,
)

from app.services.gdelt.pinned_http_transport import (
    PinnedNetworkBackend,
)


class RecordingBackend:
    def __init__(self):
        self.calls = []

    def connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        self.calls.append({
            "host": host,
            "port": port,
            "timeout": timeout,
            "local_address": local_address,
            "socket_options": socket_options,
        })

        return object()

    def sleep(self, seconds):
        pass


def test_backend_connects_to_pinned_ip_not_hostname():
    delegate = RecordingBackend()
    backend = PinnedNetworkBackend(delegate=delegate)

    backend.set_host_addresses(
        "news.example.com",
        ["93.184.216.34"],
    )

    backend.connect_tcp(
        "news.example.com",
        443,
        timeout=5,
    )

    assert len(delegate.calls) == 1
    assert delegate.calls[0]["host"] == "93.184.216.34"
    assert delegate.calls[0]["port"] == 443


def test_backend_normalizes_hostname_before_lookup():
    delegate = RecordingBackend()
    backend = PinnedNetworkBackend(delegate=delegate)

    backend.set_host_addresses(
        "news.example.com",
        ["93.184.216.34"],
    )

    backend.connect_tcp(
        "NEWS.EXAMPLE.COM.",
        443,
    )

    assert delegate.calls[0]["host"] == "93.184.216.34"


def test_backend_fails_closed_without_pinned_addresses():
    delegate = RecordingBackend()
    backend = PinnedNetworkBackend(delegate=delegate)

    with pytest.raises(httpcore.ConnectError):
        backend.connect_tcp(
            "unknown.example.com",
            443,
        )

    assert delegate.calls == []


def test_backend_rejects_private_address_when_registering():
    backend = PinnedNetworkBackend(delegate=RecordingBackend())

    with pytest.raises(ValueError):
        backend.set_host_addresses(
            "news.example.com",
            ["10.0.0.10"],
        )


def test_backend_rechecks_address_before_connecting():
    delegate = RecordingBackend()
    backend = PinnedNetworkBackend(delegate=delegate)

    # Simulate corrupted internal state to verify fail-closed behavior.
    backend._addresses_by_host["news.example.com"] = ("127.0.0.1",)

    with pytest.raises(httpcore.ConnectError):
        backend.connect_tcp(
            "news.example.com",
            443,
        )

    assert delegate.calls == []


def test_connection_resolution_returns_validated_public_addresses(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, None, ("93.184.216.34", 443)),
            (None, None, None, None, ("1.1.1.1", 443)),
        ],
    )

    host, addresses = (
        GdeltArticleFetchService._resolve_connection_addresses(
            "https://example.com/article"
        )
    )

    assert host == "example.com"
    assert set(addresses) == {
        "93.184.216.34",
        "1.1.1.1",
    }


def test_connection_resolution_rejects_mixed_public_and_private_dns(monkeypatch):
    monkeypatch.setattr(
        "app.services.gdelt.article_fetch_service.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, None, ("93.184.216.34", 443)),
            (None, None, None, None, ("10.0.0.5", 443)),
        ],
    )

    with pytest.raises(ArticleFetchError) as error:
        GdeltArticleFetchService._resolve_connection_addresses(
            "https://example.com/article"
        )

    assert error.value.code == "BLOCKED_IP"

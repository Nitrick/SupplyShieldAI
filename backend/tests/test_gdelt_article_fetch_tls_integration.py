from __future__ import annotations

import socket
import ssl
import threading
from datetime import datetime, timedelta, timezone

import httpcore
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.services.gdelt import article_fetch_service as fetch_module
from app.services.gdelt.article_fetch_service import (
    ArticleFetchError,
    GdeltArticleFetchService,
)
from app.services.gdelt.pinned_http_transport import PinnedNetworkBackend


HOST = "publisher.test"
PINNED_IP = "8.8.8.8"


def create_certificates(directory):
    now = datetime.now(timezone.utc)

    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "SupplyShield Test CA")
    ])

    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=2))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .add_extension(x509.KeyUsage(
            digital_signature=True,
            content_commitment=False,
            key_encipherment=False,
            data_encipherment=False,
            key_agreement=False,
            key_cert_sign=True,
            crl_sign=True,
            encipher_only=False,
            decipher_only=False,
        ), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, HOST)
    ])

    leaf_cert = (
        x509.CertificateBuilder()
        .subject_name(leaf_name)
        .issuer_name(ca_name)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(HOST)]),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    ca_path = directory / "test-ca.pem"
    cert_path = directory / "test-server.pem"
    key_path = directory / "test-server-key.pem"

    ca_path.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    cert_path.write_bytes(leaf_cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(leaf_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))

    return ca_path, cert_path, key_path


class LocalTLSServer:
    def __init__(self, cert_path, key_path):
        self.sni = []
        self.errors = []
        self.listener = socket.socket()
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(5)
        self.port = self.listener.getsockname()[1]

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(cert_path), str(key_path))
        context.set_servername_callback(
            lambda sock, name, ctx: self.sni.append(name)
        )

        self.context = context
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def start(self):
        self.thread.start()

    def _serve(self):
        connection = None
        try:
            connection, _ = self.listener.accept()
            with self.context.wrap_socket(connection, server_side=True) as tls:
                data = b""
                while b"\r\n\r\n" not in data and len(data) < 65536:
                    chunk = tls.recv(4096)
                    if not chunk:
                        break
                    data += chunk

                body = b"<html><body>Local TLS article response</body></html>"
                response = (
                    b"HTTP/1.1 200 OK\r\n"
                    b"Content-Type: text/html; charset=utf-8\r\n"
                    + f"Content-Length: {len(body)}\r\n".encode()
                    + b"Connection: close\r\n\r\n"
                    + body
                )
                tls.sendall(response)
        except (OSError, ssl.SSLError) as exc:
            self.errors.append(exc)
        finally:
            if connection is not None:
                try:
                    connection.close()
                except OSError:
                    pass
            self.listener.close()

    def stop(self):
        self.thread.join(timeout=6)
        if self.thread.is_alive():
            raise AssertionError("Local TLS server did not terminate.")


class LoopbackDelegate:
    """Redirects the pinned test IP to a local-only TLS server."""

    def __init__(self, port):
        self.port = port
        self.destinations = []
        self.backend = httpcore.SyncBackend()

    def connect_tcp(
        self, host, port, timeout=None,
        local_address=None, socket_options=None
    ):
        self.destinations.append((str(host), port))
        return self.backend.connect_tcp(
            host="127.0.0.1",
            port=self.port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )

    def sleep(self, seconds):
        self.backend.sleep(seconds)


def configure_test_network(monkeypatch, server, ca_path, trust_ca, hostname):
    delegate = LoopbackDelegate(server.port)
    pinned_backend = PinnedNetworkBackend(delegate=delegate)

    monkeypatch.setattr(
        fetch_module,
        "PinnedNetworkBackend",
        lambda: pinned_backend,
    )

    monkeypatch.setattr(
        GdeltArticleFetchService,
        "_resolve_connection_addresses",
        classmethod(
            lambda cls, url, deadline=None: (
                hostname,
                (PINNED_IP,),
            )
        ),
    )

    # Preserve the real resolver for the local loopback connection.
    original_getaddrinfo = socket.getaddrinfo

    def fake_dns(host, port, family=0, type=0, proto=0, flags=0):
        if host in ("127.0.0.1", "::1", "localhost"):
            return original_getaddrinfo(
                host, port, family, type, proto, flags
            )

        return [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                (PINNED_IP, port),
            )
        ]

    monkeypatch.setattr(
        fetch_module.socket,
        "getaddrinfo",
        fake_dns,
    )

    if trust_ca:
        context_factory = lambda: ssl.create_default_context(
            cafile=str(ca_path)
        )
    else:
        context_factory = lambda: ssl.create_default_context()

    monkeypatch.setattr(httpcore, "default_ssl_context", context_factory)

    return delegate


def test_trusted_certificate_and_matching_hostname(
    tmp_path, monkeypatch
):
    ca, cert, key = create_certificates(tmp_path)
    server = LocalTLSServer(cert, key)
    server.start()

    delegate = configure_test_network(
        monkeypatch, server, ca, True, HOST
    )

    try:
        service = GdeltArticleFetchService(repository=None)
        body, content_type, status, final_url = service._fetch_html(
            f"https://{HOST}/article"
        )
    finally:
        server.stop()

    assert status == 200
    assert b"Local TLS article response" in body
    assert content_type.startswith("text/html")
    assert final_url == f"https://{HOST}/article"
    assert server.sni == [HOST]
    assert delegate.destinations == [(PINNED_IP, 443)]


@pytest.mark.parametrize(
    ("request_host", "trust_ca"),
    [
        ("wrong.publisher.test", True),
        (HOST, False),
    ],
    ids=["wrong-hostname", "untrusted-certificate"],
)
def test_invalid_tls_certificate_is_rejected(
    tmp_path, monkeypatch, request_host, trust_ca
):
    ca, cert, key = create_certificates(tmp_path)
    server = LocalTLSServer(cert, key)
    server.start()

    delegate = configure_test_network(
        monkeypatch, server, ca, trust_ca, request_host
    )

    try:
        service = GdeltArticleFetchService(repository=None)

        with pytest.raises(ArticleFetchError) as error:
            service._fetch_html(f"https://{request_host}/article")

        assert error.value.code == "NETWORK_ERROR"
    finally:
        server.stop()

    assert server.sni == [request_host]
    assert delegate.destinations == [(PINNED_IP, 443)]
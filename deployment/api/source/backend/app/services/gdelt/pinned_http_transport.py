from __future__ import annotations

import ipaddress

import httpcore
import httpx
from httpx._types import SyncByteStream


class PinnedNetworkBackend(httpcore.NetworkBackend):
    """
    Connects only to explicitly supplied, validated public IP addresses.

    The HTTPCore connection retains the original hostname. This backend
    substitutes only the TCP destination IP, not the HTTP origin or TLS SNI.
    """

    def __init__(self, delegate=None):
        self._delegate = delegate or httpcore.SyncBackend()
        self._addresses_by_host: dict[str, tuple[str, ...]] = {}

    @staticmethod
    def _normalize_host(host: str) -> str:
        if not isinstance(host, str) or not host:
            raise ValueError("A valid hostname is required.")

        return (
            host.rstrip(".")
            .encode("idna")
            .decode("ascii")
            .lower()
        )

    def set_host_addresses(self, host: str, addresses) -> None:
        host_key = self._normalize_host(host)

        validated = []

        for address in addresses:
            try:
                parsed = ipaddress.ip_address(str(address))
            except ValueError as exc:
                raise ValueError("Invalid pinned IP address.") from exc

            if not parsed.is_global:
                raise ValueError(
                    "Only globally routable IP addresses can be pinned."
                )

            normalized = str(parsed)

            if normalized not in validated:
                validated.append(normalized)

        if not validated:
            raise ValueError("At least one validated IP address is required.")

        self._addresses_by_host[host_key] = tuple(validated)

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        host_key = self._normalize_host(host)
        addresses = self._addresses_by_host.get(host_key)

        if not addresses:
            raise httpcore.ConnectError(
                "No validated IP address is registered for this hostname."
            )

        last_error = None

        for address in addresses:
            ip = ipaddress.ip_address(address)

            # Recheck immediately before delegating the TCP connection.
            if not ip.is_global:
                raise httpcore.ConnectError(
                    "A non-public destination IP was rejected."
                )

            try:
                # Numeric IP only: the delegate cannot perform hostname DNS.
                return self._delegate.connect_tcp(
                    host=str(ip),
                    port=port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )

            except httpcore.ConnectTimeout as exc:
                last_error = exc

            except httpcore.ConnectError as exc:
                last_error = exc

        if isinstance(last_error, httpcore.ConnectTimeout):
            raise last_error

        raise httpcore.ConnectError(
            "All validated public IP connection attempts failed."
        ) from last_error

    def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options=None,
    ):
        raise httpcore.ConnectError(
            "Unix domain socket connections are disabled."
        )

    def sleep(self, seconds: float) -> None:
        self._delegate.sleep(seconds)


class _PinnedResponseStream(SyncByteStream):
    def __init__(self, stream, request: httpx.Request):
        self._stream = stream
        self._request = request

    def _raise_httpx_exception(self, exc: Exception) -> None:
        if isinstance(exc, httpcore.TimeoutException):
            raise httpx.TimeoutException(
                str(exc),
                request=self._request,
            ) from exc

        if isinstance(exc, httpcore.NetworkError):
            raise httpx.NetworkError(
                str(exc),
                request=self._request,
            ) from exc

        if isinstance(exc, httpcore.ProtocolError):
            raise httpx.ProtocolError(
                str(exc),
                request=self._request,
            ) from exc

        raise exc

    def __iter__(self):
        try:
            yield from self._stream
        except (
            httpcore.TimeoutException,
            httpcore.NetworkError,
            httpcore.ProtocolError,
        ) as exc:
            self._raise_httpx_exception(exc)

    def close(self) -> None:
        close = getattr(self._stream, "close", None)

        if close is not None:
            try:
                close()
            except (
                httpcore.TimeoutException,
                httpcore.NetworkError,
                httpcore.ProtocolError,
            ) as exc:
                self._raise_httpx_exception(exc)


class PinnedHTTPTransport(httpx.BaseTransport):
    """
    HTTPX transport backed by an HTTPCore connection pool using
    PinnedNetworkBackend.
    """

    def __init__(self, network_backend: PinnedNetworkBackend):
        self._pool = httpcore.ConnectionPool(
            ssl_context=httpcore.default_ssl_context(),
            network_backend=network_backend,
            max_connections=5,
            max_keepalive_connections=2,
            keepalive_expiry=5.0,
            retries=0,
            http1=True,
            http2=False,
        )

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        core_request = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=request.stream,
            extensions=request.extensions,
        )

        try:
            response = self._pool.handle_request(core_request)

        except httpcore.TimeoutException as exc:
            raise httpx.TimeoutException(
                str(exc),
                request=request,
            ) from exc

        except httpcore.NetworkError as exc:
            raise httpx.NetworkError(
                str(exc),
                request=request,
            ) from exc

        except httpcore.ProtocolError as exc:
            raise httpx.ProtocolError(
                str(exc),
                request=request,
            ) from exc

        except httpcore.UnsupportedProtocol as exc:
            raise httpx.UnsupportedProtocol(
                str(exc),
                request=request,
            ) from exc

        return httpx.Response(
            status_code=response.status,
            headers=response.headers,
            stream=_PinnedResponseStream(response.stream, request=request),
            extensions=response.extensions,
        )

    def close(self) -> None:
        self._pool.close()

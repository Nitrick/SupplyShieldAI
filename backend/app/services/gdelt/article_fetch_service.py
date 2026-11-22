import ipaddress
import logging
import socket
from time import monotonic
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura

from app.services.gdelt.pinned_http_transport import (
    PinnedHTTPTransport,
    PinnedNetworkBackend,
)


logger = logging.getLogger(__name__)


class ArticleFetchError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class GdeltArticleFetchService:
    EXTRACTOR_VERSION = "TRAFILATURA-2.3.1"
    MAX_BYTES = 1_000_000
    MAX_URL_LENGTH = 2048
    MAX_REDIRECTS = 3
    MAX_FETCH_DURATION_SECONDS = 45.0
    USER_AGENT = "SupplyShieldAI-Research/1.0"

    ALLOWED_PORTS = {
        "http": 80,
        "https": 443,
    }

    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _check_deadline(deadline: float | None) -> float | None:
        if deadline is None:
            return None

        remaining = deadline - monotonic()

        if remaining <= 0:
            raise ArticleFetchError(
                "FETCH_TIMEOUT",
                "Article fetch exceeded its overall 45-second time budget.",
            )

        return remaining

    @classmethod
    def _timeout_for_deadline(cls, deadline: float) -> httpx.Timeout:
        remaining = cls._check_deadline(deadline)

        if remaining is None:
            raise RuntimeError("A fetch deadline is required.")

        return httpx.Timeout(
            connect=min(5.0, remaining),
            read=min(10.0, remaining),
            write=min(5.0, remaining),
            pool=min(5.0, remaining),
        )

    @classmethod
    def _validate_url(
        cls,
        url: str,
        expected_source_domain: str | None = None,
        deadline: float | None = None,
    ) -> str:
        cls._check_deadline(deadline)
        if (
            not isinstance(url, str)
            or not url
            or len(url) > cls.MAX_URL_LENGTH
            or "\\" in url
            or any(character.isspace() or ord(character) < 32 for character in url)
        ):
            raise ArticleFetchError(
                "INVALID_URL",
                "URL is empty, malformed, or exceeds the allowed length.",
            )

        try:
            parsed = urlparse(url)
            port = parsed.port
            hostname = parsed.hostname
        except ValueError as exc:
            raise ArticleFetchError(
                "INVALID_URL",
                "URL authority or port is invalid.",
            ) from exc

        if parsed.scheme.lower() not in cls.ALLOWED_PORTS:
            raise ArticleFetchError(
                "UNSUPPORTED_SCHEME",
                "Only HTTP and HTTPS URLs are allowed.",
            )

        scheme = parsed.scheme.lower()

        if (not hostname or parsed.username is not None or parsed.password is not None):
            raise ArticleFetchError(
                "INVALID_URL",
                "URL hostname is missing or credentials are present.",
            )

        expected_port = cls.ALLOWED_PORTS[scheme]

        if port is not None and port != expected_port:
            raise ArticleFetchError(
                "BLOCKED_PORT",
                "Only standard HTTP and HTTPS ports are allowed.",
            )

        try:
            host = (
                hostname.rstrip(".")
                .encode("idna")
                .decode("ascii")
                .lower()
            )
        except UnicodeError as exc:
            raise ArticleFetchError(
                "INVALID_URL",
                "Hostname encoding is invalid.",
            ) from exc

        if not host or host == "localhost" or host.endswith(".localhost"):
            raise ArticleFetchError(
                "BLOCKED_HOST",
                "Localhost addresses are blocked.",
            )

        if expected_source_domain:
            try:
                expected_host = (
                    expected_source_domain.strip()
                    .rstrip(".")
                    .encode("idna")
                    .decode("ascii")
                    .lower()
                )
            except (AttributeError, UnicodeError) as exc:
                raise ArticleFetchError(
                    "INVALID_SOURCE_DOMAIN",
                    "Stored publisher domain is invalid.",
                ) from exc

            # Permit the publisher's subdomains, but not lookalike suffixes.
            if (
                not expected_host
                or not (
                    host == expected_host
                    or host.endswith("." + expected_host)
                )
            ):
                raise ArticleFetchError(
                    "SOURCE_DOMAIN_MISMATCH",
                    "URL hostname does not match the stored publisher domain.",
                )

        try:
            literal_ip = ipaddress.ip_address(host)
        except ValueError:
            try:
                resolved = socket.getaddrinfo(
                    host,
                    expected_port,
                    type=socket.SOCK_STREAM,
                )
                cls._check_deadline(deadline)
                addresses = {
                    result[4][0]
                    for result in resolved
                }
            except OSError as exc:
                cls._check_deadline(deadline)
                raise ArticleFetchError(
                    "DNS_ERROR",
                    "The article hostname could not be resolved.",
                ) from exc
        else:
            addresses = {str(literal_ip)}

        if not addresses:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The article hostname resolved to no addresses.",
            )

        if len(addresses) > 32:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The hostname returned too many IP addresses.",
            )

        for address in addresses:
            try:
                ip = ipaddress.ip_address(address)
            except ValueError as exc:
                raise ArticleFetchError(
                    "DNS_ERROR",
                    "The hostname returned an invalid IP address.",
                ) from exc

            if not ip.is_global:
                raise ArticleFetchError(
                    "BLOCKED_IP",
                    "The article hostname resolves to a non-public IP.",
                )

        cls._check_deadline(deadline)
        return url

    @classmethod
    def _resolve_connection_addresses(
        cls,
        url: str,
        deadline: float | None = None,
    ) -> tuple[str, tuple[str, ...]]:
        """
        Resolve the hostname again and return the exact public IP set
        that the network backend is allowed to connect to.

        These addresses are checked independently and then pinned to
        the actual TCP connection.
        """
        cls._check_deadline(deadline)
        try:
            parsed = urlparse(url)
            hostname = parsed.hostname
            scheme = parsed.scheme.lower()
            port = parsed.port or cls.ALLOWED_PORTS.get(scheme)
        except ValueError as exc:
            raise ArticleFetchError(
                "INVALID_URL",
                "URL authority or port is invalid.",
            ) from exc

        if not hostname or not port:
            raise ArticleFetchError(
                "INVALID_URL",
                "URL hostname or port is invalid.",
            )

        try:
            host = (
                hostname.rstrip(".")
                .encode("idna")
                .decode("ascii")
                .lower()
            )
        except UnicodeError as exc:
            raise ArticleFetchError(
                "INVALID_URL",
                "Hostname encoding is invalid.",
            ) from exc

        try:
            literal_ip = ipaddress.ip_address(host)
        except ValueError:
            try:
                resolved = socket.getaddrinfo(
                    host,
                    port,
                    type=socket.SOCK_STREAM,
                )
                cls._check_deadline(deadline)

                addresses = {
                    str(result[4][0])
                    for result in resolved
                }

            except OSError as exc:
                cls._check_deadline(deadline)
                raise ArticleFetchError(
                    "DNS_ERROR",
                    "The article hostname could not be resolved for connection pinning.",
                ) from exc
        else:
            addresses = {str(literal_ip)}

        if not addresses:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The article hostname resolved to no addresses.",
            )

        if len(addresses) > 32:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The hostname returned too many IP addresses.",
            )

        for address in addresses:
            try:
                ip = ipaddress.ip_address(address)
            except ValueError as exc:
                raise ArticleFetchError(
                    "DNS_ERROR",
                    "The hostname returned an invalid IP address.",
                ) from exc

            if not ip.is_global:
                raise ArticleFetchError(
                    "BLOCKED_IP",
                    "The article hostname resolves to a non-public IP.",
                )

        cls._check_deadline(deadline)
        return host, tuple(sorted(addresses))

    def _fetch_html(
        self,
        url: str,
        expected_source_domain: str | None = None,
        deadline: float | None = None,
    ) -> tuple[bytes, str, int, str]:
        if deadline is None:
            deadline = monotonic() + self.MAX_FETCH_DURATION_SECONDS

        self._check_deadline(deadline)
        current_url = url

        timeout = httpx.Timeout(
            connect=5.0,
            read=10.0,
            write=5.0,
            pool=5.0,
        )

        network_backend = PinnedNetworkBackend()
        transport = PinnedHTTPTransport(network_backend)

        with httpx.Client(
            transport=transport,
            timeout=timeout,
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Encoding": "identity",
            },
        ) as client:

            for redirect_count in range(self.MAX_REDIRECTS + 1):
                self._check_deadline(deadline)
                # Every redirect target is independently validated.
                self._validate_url(
                    current_url,
                    expected_source_domain=expected_source_domain,
                    deadline=deadline,
                )

                self._check_deadline(deadline)
                pinned_host, pinned_addresses = (
                    self._resolve_connection_addresses(
                        current_url,
                        deadline=deadline,
                    )
                )
                network_backend.set_host_addresses(
                    pinned_host,
                    pinned_addresses,
                )

                try:
                    with client.stream(
                        "GET",
                        current_url,
                        timeout=self._timeout_for_deadline(deadline),
                    ) as response:
                        status = response.status_code
                        self._check_deadline(deadline)

                        if status in {301, 302, 303, 307, 308}:
                            location = response.headers.get("location")

                            if not location:
                                raise ArticleFetchError(
                                    "INVALID_REDIRECT",
                                    "Redirect has no Location header.",
                                )

                            if redirect_count >= self.MAX_REDIRECTS:
                                raise ArticleFetchError(
                                    "TOO_MANY_REDIRECTS",
                                    "Redirect limit exceeded.",
                                )

                            redirect_url = urljoin(current_url, location)

                            # Validate the destination first so private IPs
                            # and disallowed publisher domains retain their
                            # specific security error codes.
                            self._validate_url(
                                redirect_url,
                                expected_source_domain=expected_source_domain,
                                deadline=deadline,
                            )

                            current_scheme = urlparse(
                                current_url).scheme.lower()
                            redirect_scheme = urlparse(
                                redirect_url).scheme.lower()

                            if (
                                current_scheme == "https"
                                and redirect_scheme == "http"
                            ):
                                raise ArticleFetchError(
                                    "INSECURE_REDIRECT",
                                    "HTTPS-to-HTTP redirects are blocked.",
                                )

                            current_url = redirect_url
                            continue

                        if status != 200:
                            raise ArticleFetchError(
                                "HTTP_ERROR",
                                f"Publisher returned HTTP {status}.",
                            )

                        content_type = response.headers.get(
                            "content-type",
                            "",
                        ).lower()

                        media_type = content_type.split(";", 1)[0].strip()

                        if media_type not in {
                            "text/html",
                            "application/xhtml+xml",
                        }:
                            raise ArticleFetchError(
                                "UNSUPPORTED_CONTENT_TYPE",
                                "Publisher did not return HTML.",
                            )

                        content_encoding = response.headers.get(
                            "content-encoding",
                            "",
                        ).strip().lower()

                        if content_encoding not in {"", "identity"}:
                            raise ArticleFetchError(
                                "UNSUPPORTED_CONTENT_ENCODING",
                                "Compressed publisher responses are not accepted.",
                            )

                        content_length = response.headers.get("content-length")

                        if content_length is not None:
                            try:
                                declared_length = int(content_length)
                            except (TypeError, ValueError) as exc:
                                raise ArticleFetchError(
                                    "INVALID_CONTENT_LENGTH",
                                    "Invalid response Content-Length.",
                                ) from exc

                            if declared_length < 0:
                                raise ArticleFetchError(
                                    "INVALID_CONTENT_LENGTH",
                                    "Negative response Content-Length.",
                                )

                            if declared_length > self.MAX_BYTES:
                                raise ArticleFetchError(
                                    "TOO_LARGE",
                                    "Article exceeds the size limit.",
                                )

                        chunks = []
                        total_bytes = 0

                        for chunk in response.iter_bytes():
                            # Check immediately after each blocking read.
                            self._check_deadline(deadline)
                            total_bytes += len(chunk)

                            if total_bytes > self.MAX_BYTES:
                                raise ArticleFetchError(
                                    "TOO_LARGE",
                                    "Article exceeds the size limit.",
                                )

                            chunks.append(chunk)

                        self._check_deadline(deadline)
                        return (
                            b"".join(chunks),
                            content_type,
                            status,
                            current_url,
                        )

                except httpx.TimeoutException as exc:
                    # A request timeout that reaches the overall deadline
                    # is reported as FETCH_TIMEOUT, not an ordinary TIMEOUT.
                    self._check_deadline(deadline)
                    raise ArticleFetchError(
                        "TIMEOUT",
                        "Publisher request timed out.",
                    ) from exc

                except httpx.HTTPError as exc:
                    raise ArticleFetchError(
                        "NETWORK_ERROR",
                        "Could not retrieve the publisher response.",
                    ) from exc

        raise ArticleFetchError(
            "FETCH_FAILED",
            "Article could not be retrieved.",
        )

    def fetch_article(self, article: dict) -> dict:
        article_id = article["article_id"]

        try:
            deadline = monotonic() + self.MAX_FETCH_DURATION_SECONDS
            self._check_deadline(deadline)
            url = self._validate_url(
                article["canonical_url"],
                expected_source_domain=article.get("source_domain"),
                deadline=deadline,
            )

            html, content_type, status, final_url = self._fetch_html(
                url,
                expected_source_domain=article.get("source_domain"),
                deadline=deadline,
            )

            self._check_deadline(deadline)
            downloaded_html = html.decode("utf-8", errors="replace")
            self._check_deadline(deadline)

            extracted_text = trafilatura.extract(
                downloaded_html,
                include_comments=False,
                include_tables=True,
                favor_precision=True,
            )
            self._check_deadline(deadline)

            metadata = trafilatura.extract_metadata(downloaded_html)
            self._check_deadline(deadline)

            if not extracted_text or len(extracted_text.strip()) < 100:
                result = {
                    "article_id": article_id,
                    "fetch_status": "EXTRACTION_FAILED",
                    "final_url": final_url,
                    "http_status": status,
                    "content_type": content_type,
                    "title": metadata.title if metadata else None,
                    "extracted_text": None,
                    "extractor_version": self.EXTRACTOR_VERSION,
                    "error_code": "INSUFFICIENT_EXTRACTED_TEXT",
                    "error_message": "No sufficiently readable article text found.",
                }
            else:
                result = {
                    "article_id": article_id,
                    "fetch_status": "FETCHED",
                    "final_url": final_url,
                    "http_status": status,
                    "content_type": content_type,
                    "title": metadata.title if metadata else None,
                    "extracted_text": extracted_text.strip(),
                    "extractor_version": self.EXTRACTOR_VERSION,
                    "error_code": None,
                    "error_message": None,
                }

        except ArticleFetchError as exc:
            status = (
                "HTTP_ERROR"
                if exc.code == "HTTP_ERROR"
                else "FETCH_FAILED"
            )

            result = {
                "article_id": article_id,
                "fetch_status": status,
                "final_url": None,
                "http_status": None,
                "content_type": None,
                "title": None,
                "extracted_text": None,
                "extractor_version": self.EXTRACTOR_VERSION,
                "error_code": exc.code,
                "error_message": str(exc),
            }

        except Exception:
            logger.exception(
                "Unexpected article processing error for article_id=%s",
                article_id,
            )
            result = {
                "article_id": article_id,
                "fetch_status": "EXTRACTION_FAILED",
                "final_url": None,
                "http_status": None,
                "content_type": None,
                "title": None,
                "extracted_text": None,
                "extractor_version": self.EXTRACTOR_VERSION,
                "error_code": "UNEXPECTED_ERROR",
                "error_message": "Unexpected article processing error.",
            }

        self.repository.save_content(result)
        return result

    def fetch_batch(
        self,
        limit: int = 25,
        retry_failed: bool = False,
    ) -> dict:
        if limit < 1 or limit > 100:
            raise ValueError("Batch size must be between 1 and 100.")

        articles = self.repository.get_articles_to_fetch(
            limit=limit,
            retry_failed=retry_failed,
        )

        results = [
            self.fetch_article(article)
            for article in articles
        ]

        counts = {}

        for result in results:
            status = result["fetch_status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "requested": len(articles),
            "processed": len(results),
            "by_status": counts,
            "results": results,
        }

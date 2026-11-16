
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura


class ArticleFetchError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class GdeltArticleFetchService:
    EXTRACTOR_VERSION = "TRAFILATURA-2.3.1"
    MAX_BYTES = 1_000_000
    MAX_REDIRECTS = 3
    USER_AGENT = "SupplyShieldAI-Research/1.0"

    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _validate_url(url: str) -> str:
        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            raise ArticleFetchError(
                "UNSUPPORTED_SCHEME",
                "Only HTTP and HTTPS URLs are allowed.",
            )

        if not parsed.hostname or parsed.username or parsed.password:
            raise ArticleFetchError(
                "INVALID_URL",
                "URL hostname is missing or credentials are present.",
            )

        host = parsed.hostname.lower()

        if host == "localhost" or host.endswith(".localhost"):
            raise ArticleFetchError(
                "BLOCKED_HOST",
                "Localhost addresses are blocked.",
            )

        try:
            addresses = {
                result[4][0]
                for result in socket.getaddrinfo(
                    host,
                    parsed.port or (443 if parsed.scheme == "https" else 80),
                    type=socket.SOCK_STREAM,
                )
            }
        except socket.gaierror as exc:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The article hostname could not be resolved.",
            ) from exc

        if not addresses:
            raise ArticleFetchError(
                "DNS_ERROR",
                "The article hostname resolved to no addresses.",
            )

        for address in addresses:
            ip = ipaddress.ip_address(address)

            if not ip.is_global:
                raise ArticleFetchError(
                    "BLOCKED_IP",
                    "The article hostname resolves to a non-public IP.",
                )

        return url

    def _fetch_html(self, url: str) -> tuple[bytes, str, int]:
        current_url = url

        timeout = httpx.Timeout(
            connect=5.0,
            read=10.0,
            write=5.0,
            pool=5.0,
        )

        with httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
            },
        ) as client:

            for redirect_count in range(self.MAX_REDIRECTS + 1):
                self._validate_url(current_url)

                try:
                    with client.stream("GET", current_url) as response:
                        status = response.status_code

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

                            current_url = urljoin(current_url, location)
                            continue

                        if status != 200:
                            raise ArticleFetchError(
                                "HTTP_ERROR",
                                f"Publisher returned HTTP {status}.",
                            )

                        content_type = response.headers.get(
                            "content-type", ""
                        ).lower()

                        if not any(
                            value in content_type
                            for value in (
                                "text/html",
                                "application/xhtml+xml",
                            )
                        ):
                            raise ArticleFetchError(
                                "UNSUPPORTED_CONTENT_TYPE",
                                "Publisher did not return HTML.",
                            )

                        content_length = response.headers.get(
                            "content-length"
                        )

                        if content_length:
                            try:
                                if int(content_length) > self.MAX_BYTES:
                                    raise ArticleFetchError(
                                        "TOO_LARGE",
                                        "Article exceeds the size limit.",
                                    )
                            except ValueError:
                                raise ArticleFetchError(
                                    "INVALID_CONTENT_LENGTH",
                                    "Invalid response Content-Length.",
                                )

                        chunks = []
                        total_bytes = 0

                        for chunk in response.iter_bytes():
                            total_bytes += len(chunk)

                            if total_bytes > self.MAX_BYTES:
                                raise ArticleFetchError(
                                    "TOO_LARGE",
                                    "Article exceeds the size limit.",
                                )

                            chunks.append(chunk)

                        return (
                            b"".join(chunks),
                            content_type,
                            status,
                        )

                except httpx.TimeoutException as exc:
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
            url = self._validate_url(article["canonical_url"])
            html, content_type, status = self._fetch_html(url)

            downloaded_html = html.decode("utf-8", errors="replace")

            extracted_text = trafilatura.extract(
                downloaded_html,
                include_comments=False,
                include_tables=True,
                favor_precision=True,
            )

            metadata = trafilatura.extract_metadata(downloaded_html)

            if not extracted_text or len(extracted_text.strip()) < 100:
                result = {
                    "article_id": article_id,
                    "fetch_status": "EXTRACTION_FAILED",
                    "final_url": url,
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
                    "final_url": url,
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

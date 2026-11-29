"""Bounded ingestion of the public GDELT 2.0 fifteen-minute export."""

from __future__ import annotations

import hashlib
import io
import tempfile
import zipfile

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit, urlunsplit

import httpx


class GdeltLiveIngestionError(RuntimeError):
    """Raised when a live GDELT sync cannot be completed safely."""


class GdeltLiveIngestionService:
    """Download one current GDELT export and feed the existing ingestor.

    This is deliberately a bounded, operator-triggered sync. It does not run
    a background crawler, it never executes article URLs, and it records the
    provider URL, export slot, checksum, and ingestion result for audit.
    """

    MANIFEST_URL = "https://data.gdeltproject.org/gdeltv2/lastupdate.txt"
    ATTRIBUTION_URL = "https://www.gdeltproject.org/"
    ALLOWED_HOST = "data.gdeltproject.org"
    MAX_MANIFEST_BYTES = 64 * 1024
    MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
    MAX_MEMBER_BYTES = 200 * 1024 * 1024
    HTTP_TIMEOUT = httpx.Timeout(connect=10.0, read=60.0, write=10.0, pool=10.0)

    def __init__(
        self,
        repository,
        ingestion_service,
        *,
        fetch_text: Callable[[str], str] | None = None,
        fetch_bytes: Callable[[str], bytes] | None = None,
    ):
        self.repository = repository
        self.ingestion_service = ingestion_service
        self._fetch_text_override = fetch_text
        self._fetch_bytes_override = fetch_bytes

    def status(self) -> dict:
        return {
            "provider": "GDELT",
            "mode": "LIVE_15_MINUTE_EXPORT",
            "manifest_url": self.MANIFEST_URL,
            "attribution_url": self.ATTRIBUTION_URL,
            "latest_run": self.repository.get_latest_ingestion_run(),
        }

    @staticmethod
    def _https_data_url(value: str) -> str:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() not in {"http", "https"}:
            raise GdeltLiveIngestionError("The GDELT manifest returned an unsupported URL scheme.")
        if (parsed.hostname or "").lower() != GdeltLiveIngestionService.ALLOWED_HOST:
            raise GdeltLiveIngestionError("The GDELT manifest returned an unexpected download host.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise GdeltLiveIngestionError("The GDELT download URL contains unsupported URL components.")

        return urlunsplit(("https", parsed.hostname.lower(), parsed.path, "", ""))

    def _fetch_text(self, url: str) -> str:
        if self._fetch_text_override is not None:
            return self._fetch_text_override(url)

        response = httpx.get(
            url,
            timeout=self.HTTP_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": "SupplyShieldAI-GDELT-Sync/1.0"},
        )
        response.raise_for_status()
        if len(response.content) > self.MAX_MANIFEST_BYTES:
            raise GdeltLiveIngestionError("The GDELT manifest exceeded the safety limit.")
        return response.text

    def _fetch_bytes(self, url: str) -> bytes:
        if self._fetch_bytes_override is not None:
            content = self._fetch_bytes_override(url)
        else:
            response = httpx.get(
                url,
                timeout=self.HTTP_TIMEOUT,
                follow_redirects=True,
                headers={"User-Agent": "SupplyShieldAI-GDELT-Sync/1.0"},
            )
            response.raise_for_status()
            content = response.content

        if len(content) > self.MAX_ARCHIVE_BYTES:
            raise GdeltLiveIngestionError("The GDELT export exceeded the download safety limit.")
        return content

    def _latest_export(self) -> dict:
        manifest = self._fetch_text(self.MANIFEST_URL)

        for line in manifest.splitlines():
            fields = line.split()
            if len(fields) < 3 or not fields[2].lower().endswith(".export.csv.zip"):
                continue

            try:
                expected_bytes = int(fields[0])
            except ValueError as exc:
                raise GdeltLiveIngestionError("The GDELT manifest returned an invalid file size.") from exc

            source_url = self._https_data_url(fields[2])
            filename = Path(urlsplit(source_url).path).name
            timestamp = filename.split(".", 1)[0]

            manifest_md5 = fields[1].lower()
            if (
                len(manifest_md5) != 32
                or any(character not in "0123456789abcdef" for character in manifest_md5)
            ):
                raise GdeltLiveIngestionError(
                    "The GDELT manifest returned an invalid archive checksum."
                )

            if len(timestamp) != 14 or not timestamp.isdigit():
                raise GdeltLiveIngestionError("The GDELT manifest returned an invalid export timestamp.")

            return {
                "source_type": "GDELT_2.0_LIVE_EXPORT",
                "source_url": source_url,
                "export_timestamp": timestamp,
                "dataset_date": timestamp[:8],
                "manifest_expected_bytes": expected_bytes,
                "manifest_md5": manifest_md5,
            }

        raise GdeltLiveIngestionError("The GDELT manifest did not contain a current events export.")

    @staticmethod
    def _zip_member(archive_bytes: bytes) -> tuple[str, bytes]:
        try:
            archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
        except zipfile.BadZipFile as exc:
            raise GdeltLiveIngestionError("The GDELT download was not a valid ZIP archive.") from exc

        with archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
            csv_files = [item for item in files if item.filename.lower().endswith(".csv")]

            if len(csv_files) != 1:
                raise GdeltLiveIngestionError("The GDELT export archive did not contain exactly one CSV member.")

            item = csv_files[0]
            safe_name = Path(item.filename).name
            if safe_name != item.filename or item.file_size > GdeltLiveIngestionService.MAX_MEMBER_BYTES:
                raise GdeltLiveIngestionError("The GDELT archive member failed the extraction safety checks.")

            return safe_name, archive.read(item)

    def ingest_latest(self) -> dict:
        fetched_at = datetime.now(timezone.utc).isoformat()
        metadata = {
            "source_type": "GDELT_2.0_LIVE_EXPORT",
            "fetched_at": fetched_at,
            "manifest_url": self.MANIFEST_URL,
        }

        try:
            metadata.update(self._latest_export())
            archive_bytes = self._fetch_bytes(metadata["source_url"])

            archive_md5 = hashlib.md5(archive_bytes).hexdigest()
            metadata["archive_md5"] = archive_md5
            if archive_md5 != metadata["manifest_md5"]:
                raise GdeltLiveIngestionError(
                    "The GDELT archive checksum did not match the manifest."
                )

            if (
                metadata.get("manifest_expected_bytes", 0) > 0
                and len(archive_bytes) > self.MAX_ARCHIVE_BYTES
            ):
                raise GdeltLiveIngestionError("The GDELT export size is above the configured safety limit.")

            member_name, csv_bytes = self._zip_member(archive_bytes)

            with tempfile.TemporaryDirectory(prefix="supplyshield-gdelt-") as temp_dir:
                csv_path = Path(temp_dir) / member_name
                csv_path.write_bytes(csv_bytes)
                ingestion = self.ingestion_service.ingest_file(
                    csv_path,
                    dataset_date=metadata["dataset_date"],
                )

            result = {
                **metadata,
                "archive_bytes": len(archive_bytes),
                "archive_md5": archive_md5,
                "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
                "record_format": "GDELT 2.0 tab-delimited 61-column export",
                "status": "COMPLETED",
                "ingestion": ingestion,
            }
            run_id = self.repository.save_ingestion_run(result, status="COMPLETED")
            result["run_id"] = run_id
            return result

        except Exception as exc:
            message = str(exc).strip() or "Unknown live ingestion error."
            safe_message = (
                message
                if isinstance(exc, GdeltLiveIngestionError)
                else "The live GDELT export could not be downloaded or processed."
            )
            failure = {**metadata, "status": "FAILED"}
            self.repository.save_ingestion_run(
                failure,
                status="FAILED",
                error_message=safe_message,
            )
            if isinstance(exc, GdeltLiveIngestionError):
                raise
            raise GdeltLiveIngestionError(safe_message) from exc

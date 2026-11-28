import json
import logging
import time
from contextvars import ContextVar
from datetime import datetime, timezone
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


REQUEST_ID_HEADER = "X-Request-ID"
_request_id: ContextVar[str | None] = ContextVar(
    "supplyshield_request_id",
    default=None,
)


def get_request_id() -> str | None:
    return _request_id.get()


def _request_id_from_header(value: str | None) -> str:
    if value and 1 <= len(value) <= 128 and value.isprintable():
        return value

    return str(uuid4())


class StructuredLogFormatter(logging.Formatter):
    """Emit operational log records as compact JSON without secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        request_id = getattr(record, "request_id", None)

        if request_id:
            payload["request_id"] = request_id

        for field_name in (
            "method",
            "path",
            "status_code",
            "duration_ms",
        ):
            value = getattr(record, field_name, None)

            if value is not None:
                payload[field_name] = value

        if record.exc_info:
            payload["exception"] = self.formatException(
                record.exc_info
            )

        return json.dumps(payload, separators=(",", ":"))


def configure_logging() -> None:
    logger = logging.getLogger("supplyshield")

    if logger.handlers:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(StructuredLogFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = _request_id_from_header(
            request.headers.get(REQUEST_ID_HEADER)
        )
        token = _request_id.set(request_id)
        started = time.perf_counter()
        logger = logging.getLogger("supplyshield.http")

        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round(
                        (time.perf_counter() - started) * 1000,
                        2,
                    ),
                },
            )
            raise
        finally:
            _request_id.reset(token)

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )
        response.headers[REQUEST_ID_HEADER] = request_id
        response.headers["X-Response-Time-Ms"] = str(duration_ms)

        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )

        return response

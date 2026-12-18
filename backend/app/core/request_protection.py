"""Bounded API requests and privacy-conscious request logging."""

import asyncio
import json
import logging
import math
import time

from collections import deque
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.core.config import PROJECT_ROOT


logger = logging.getLogger("uvicorn.error")


class RequestProtectionSettings(BaseSettings):
    """Configurable API resource protection."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="API_PROTECTION_",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    rate_limit_enabled: bool = False

    general_requests_per_minute: int = Field(
        default=120,
        ge=1,
        le=10000,
    )

    ai_requests_per_minute: int = Field(
        default=10,
        ge=1,
        le=1000,
    )

    max_upload_body_bytes: int = Field(
        default=6 * 1024 * 1024,
        ge=1,
        le=10 * 1024 * 1024,
    )

    max_json_body_bytes: int = Field(
        default=64 * 1024,
        ge=1,
        le=1024 * 1024,
    )

    body_timeout_seconds: float = Field(
        default=15.0,
        gt=0,
        le=120,
    )

    log_requests: bool = True


class SlidingWindowLimiter:
    """Process-wide sliding-window request limits."""

    WINDOW_SECONDS = 60.0

    def __init__(self):
        self._buckets = {
            "general": deque(),
            "ai": deque(),
        }

        self._lock = Lock()

    def acquire(
        self,
        bucket: str,
        limit: int,
        now: float | None = None,
    ) -> tuple[bool, int]:

        with self._lock:

            timestamp = (
                time.monotonic()
                if now is None
                else now
            )

            entries = self._buckets[bucket]
            cutoff = timestamp - self.WINDOW_SECONDS

            while entries and entries[0] <= cutoff:
                entries.popleft()

            if len(entries) >= limit:
                retry_after = max(
                    1,
                    math.ceil(
                        self.WINDOW_SECONDS
                        - (timestamp - entries[0])
                    ),
                )

                return False, retry_after

            entries.append(timestamp)

            return True, 0


def classify_request(
    path: str,
    method: str,
) -> str:
    """Classify requests without retaining raw dataset IDs."""

    normalized_path = path.rstrip("/")

    if normalized_path == "/health":
        return "health"

    if normalized_path.startswith("/api/v1/auth/"):
        return "authentication"

    if normalized_path.startswith("/api/v1/datasets/"):

        if method == "POST":

            if normalized_path.endswith("/upload"):
                return "upload"

            if normalized_path.endswith("/query"):
                return "ai_query"

            if normalized_path.endswith("/agent"):
                return "agent"

        return "dataset"

    if normalized_path.startswith("/api/v1/"):
        return "api"

    return "other"


class RequestProtectionMiddleware:
    """Limit API requests and record sanitized metadata."""

    def __init__(
        self,
        app: ASGIApp,
        settings: RequestProtectionSettings,
    ):
        self.app = app
        self.settings = settings
        self.limiter = SlidingWindowLimiter()

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        started = time.perf_counter()

        path = scope.get("path", "")
        method = scope.get("method", "OTHER")

        if method not in {
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "HEAD",
            "OPTIONS",
        }:
            method = "OTHER"

        category = classify_request(path, method)

        is_api = path.startswith("/api/v1/")

        status_code = None

        async def send_with_request_id(message: Message):
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id

            await send(message)

        async def reject(
            code: int,
            description: str,
            retry_after: int | None = None,
        ):
            headers = {}

            if retry_after is not None:
                headers["Retry-After"] = str(retry_after)

            response = JSONResponse(
                status_code=code,
                content={"detail": description},
                headers=headers,
            )

            await response(
                scope,
                receive,
                send_with_request_id,
            )

        try:

            if (
                is_api
                and self.settings.rate_limit_enabled
            ):
                is_ai = category in {"ai_query", "agent"}

                bucket = "ai" if is_ai else "general"

                limit = (
                    self.settings.ai_requests_per_minute
                    if is_ai
                    else self.settings.general_requests_per_minute
                )

                allowed, retry_after = self.limiter.acquire(
                    bucket,
                    limit,
                )

                if not allowed:
                    await reject(
                        429,
                        "Request rate limit exceeded.",
                        retry_after,
                    )
                    return

            if (
                is_api
                and method in {"POST", "PUT", "PATCH"}
            ):
                maximum = (
                    self.settings.max_upload_body_bytes
                    if category == "upload"
                    else self.settings.max_json_body_bytes
                )

                content_lengths = Headers(
                    scope=scope
                ).getlist("content-length")

                if content_lengths:

                    length = content_lengths[0]

                    if (
                        len(content_lengths) != 1
                        or not length.isascii()
                        or not length.isdigit()
                        or len(length) > 20
                    ):
                        await reject(
                            400,
                            "Invalid Content-Length.",
                        )
                        return

                    if int(length) > maximum:
                        await reject(
                            413,
                            "Request body exceeds "
                            "the configured limit.",
                        )
                        return

                body = bytearray()

                try:

                    async with asyncio.timeout(
                        self.settings.body_timeout_seconds
                    ):

                        while True:

                            message = await receive()

                            if (
                                message["type"]
                                == "http.disconnect"
                            ):
                                return

                            chunk = message.get("body", b"")

                            if len(body) + len(chunk) > maximum:
                                await reject(
                                    413,
                                    "Request body exceeds "
                                    "the configured limit.",
                                )
                                return

                            body.extend(chunk)

                            if not message.get(
                                "more_body",
                                False,
                            ):
                                break

                except TimeoutError:
                    await reject(
                        408,
                        "Request body timed out.",
                    )
                    return

                body_delivered = False

                async def replay_receive():
                    nonlocal body_delivered

                    if not body_delivered:
                        body_delivered = True

                        return {
                            "type": "http.request",
                            "body": bytes(body),
                            "more_body": False,
                        }

                    return await receive()

                await self.app(
                    scope,
                    replay_receive,
                    send_with_request_id,
                )

            else:
                await self.app(
                    scope,
                    receive,
                    send_with_request_id,
                )

        finally:

            if self.settings.log_requests:

                logger.info(
                    "request_complete %s",
                    json.dumps({
                        "request_id": request_id,
                        "method": method,
                        "category": category,
                        "status_code": status_code,
                        "duration_ms": round(
                            (
                                time.perf_counter()
                                - started
                            ) * 1000,
                            3,
                        ),
                    }),
                )


def configure_request_protection(
    app: FastAPI,
    settings: RequestProtectionSettings,
) -> None:

    app.add_middleware(
        RequestProtectionMiddleware,
        settings=settings,
    )

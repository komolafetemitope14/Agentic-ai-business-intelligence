"""HTTP security controls for the business intelligence API."""

from fastapi import FastAPI

from starlette.datastructures import MutableHeaders

from starlette.middleware.trustedhost import (
    TrustedHostMiddleware,
)

from starlette.types import (
    ASGIApp,
    Message,
    Receive,
    Scope,
    Send,
)


class SecurityHeadersMiddleware:
    """Apply baseline security headers to HTTP responses."""

    def __init__(
        self,
        app: ASGIApp,
    ) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:

        if scope["type"] != "http":
            await self.app(
                scope,
                receive,
                send,
            )
            return

        async def send_secure(
            message: Message,
        ) -> None:

            if message["type"] == "http.response.start":

                headers = MutableHeaders(
                    scope=message
                )

                headers["X-Content-Type-Options"] = (
                    "nosniff"
                )

                headers["X-Frame-Options"] = "DENY"

                headers["Referrer-Policy"] = (
                    "no-referrer"
                )

                headers["Cache-Control"] = "no-store"

            await send(message)

        await self.app(
            scope,
            receive,
            send_secure,
        )


def configure_http_security(
    app: FastAPI,
    allowed_hosts: list[str],
) -> None:
    """Register application-level HTTP security controls."""

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=allowed_hosts,
        www_redirect=False,
    )

    # Register last so handled host-validation errors
    # also receive the security response headers.

    app.add_middleware(
        SecurityHeadersMiddleware
    )

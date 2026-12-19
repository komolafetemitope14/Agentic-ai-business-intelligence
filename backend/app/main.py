"""FastAPI application entry point."""

from fastapi import Depends, FastAPI

from backend.app.api.routes.datasets import (
    router as datasets_router,
)

from backend.app.api.routes.analytics import (
    router as analytics_router,
)

from backend.app.api.routes.query import (
    router as query_router,
)

from backend.app.api.routes.agent import (
    router as agent_router,
)

from backend.app.core.config import Settings

from backend.app.core.security import (
    configure_http_security,
)

from backend.app.core.authentication import (
    AccessTokenVerifier,
    AuthenticationSettings,
    Principal,
    require_principal,
)

from backend.app.core.request_protection import (
    RequestProtectionSettings,
    configure_request_protection,
)


def create_app(
    settings: Settings | None = None,
    authentication_settings:
        AuthenticationSettings | None = None,
    protection_settings:
        RequestProtectionSettings | None = None,
) -> FastAPI:
    """Create the configured FastAPI application."""

    configuration = (
        settings
        if settings is not None
        else Settings()
    )

    # Production remains blocked while the complete
    # identity and deployment architecture is prepared.

    if configuration.app_environment == "production":
        raise RuntimeError(
            "Production startup is disabled until "
            "authentication and dataset authorization "
            "have been implemented."
        )

    auth_configuration = (
        authentication_settings
        if authentication_settings is not None
        else AuthenticationSettings()
    )

    protection_configuration = (
        protection_settings
        if protection_settings is not None
        else RequestProtectionSettings()
    )

    verifier = None

    if auth_configuration.mode == "local_jwt":

        verifier = AccessTokenVerifier(
            auth_configuration
        )

    docs_enabled = configuration.api_docs_enabled

    application = FastAPI(
        title=configuration.app_name,
        description=(
            "AI-powered business analytics "
            "and intelligence API"
        ),
        version=configuration.app_version,
        docs_url=(
            "/docs"
            if docs_enabled
            else None
        ),
        redoc_url=(
            "/redoc"
            if docs_enabled
            else None
        ),
        openapi_url=(
            "/openapi.json"
            if docs_enabled
            else None
        ),
    )

    application.state.access_token_verifier = (
        verifier
    )

    configure_request_protection(
        application,
        protection_configuration,
    )

    configure_http_security(
        application,
        allowed_hosts=(
            configuration.api_allowed_hosts
        ),
    )

    protected_dependencies = (
        [Depends(require_principal)]
        if verifier is not None
        else []
    )

    for router in (
        datasets_router,
        analytics_router,
        query_router,
        agent_router,
    ):
        application.include_router(
            router,
            dependencies=protected_dependencies,
        )

    @application.get("/")
    def root():
        return {
            "message": (
                "Welcome to Agentic AI "
                "Business Intelligence Platform"
            ),
            "version": configuration.app_version,
        }

    @application.get("/health")
    def health_check():
        return {
            "status": "healthy",
        }

    @application.get("/api/v1/auth/me")
    def current_user(
        principal: Principal = Depends(
            require_principal
        ),
    ):
        return {
            "issuer": principal.issuer,
            "subject": principal.subject,
            "scopes": list(principal.scopes),
        }

    return application


app = create_app()

"""Local JWT access-token verification and API authentication."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import jwt

from cryptography.exceptions import UnsupportedAlgorithm

from cryptography.hazmat.primitives import (
    serialization,
)

from cryptography.hazmat.primitives.asymmetric.rsa import (
    RSAPublicKey,
)

from fastapi import (
    Depends,
    HTTPException,
    Request,
)

from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from pydantic import Field, model_validator

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

from backend.app.core.config import PROJECT_ROOT


REQUIRED_ACCESS_SCOPE = "bi:access"

MAX_TOKEN_LENGTH = 8192

MAX_PUBLIC_KEY_SIZE = 16384


class AuthenticationConfigurationError(Exception):
    """Invalid authentication configuration."""


class AuthenticationError(Exception):
    """Invalid or expired access token."""


class InsufficientScopeError(Exception):
    """Access token does not grant BI access."""


class AuthenticationSettings(BaseSettings):
    """Authentication configuration."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="AUTH_",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    mode: Literal[
        "disabled",
        "local_jwt",
    ] = "disabled"

    issuer: str = ""

    audience: str = ""

    public_key_file: Path | None = None

    max_token_lifetime_seconds: int = Field(
        default=3600,
        ge=60,
        le=3600,
    )

    @model_validator(mode="after")
    def validate_configuration(self):

        if self.mode == "disabled":
            return self

        if not self.issuer or not self.audience:
            raise ValueError(
                "Authentication issuer and audience "
                "are required."
            )

        try:
            issuer_url = urlsplit(self.issuer)
        except ValueError:
            raise ValueError(
                "Invalid authentication issuer."
            ) from None

        if (
            issuer_url.scheme != "https"
            or not issuer_url.hostname
            or issuer_url.username is not None
            or issuer_url.password is not None
            or issuer_url.query
            or issuer_url.fragment
        ):
            raise ValueError(
                "Authentication issuer must be "
                "an HTTPS identifier."
            )

        if (
            self.audience != self.audience.strip()
            or len(self.audience) > 512
        ):
            raise ValueError(
                "Invalid API audience."
            )

        if self.public_key_file is None:
            raise ValueError(
                "A trusted RSA public key is required."
            )

        return self


@dataclass(frozen=True, slots=True)
class Principal:
    """Identity established from a verified access token."""

    issuer: str

    subject: str

    scopes: tuple[str, ...]


class AccessTokenVerifier:
    """Verify RS256 access tokens using a pinned public key."""

    def __init__(
        self,
        settings: AuthenticationSettings,
    ):
        if (
            settings.mode != "local_jwt"
            or settings.public_key_file is None
        ):
            raise AuthenticationConfigurationError(
                "JWT authentication is not configured."
            )

        self.settings = settings

        try:
            with settings.public_key_file.open("rb") as file:

                key_data = file.read(
                    MAX_PUBLIC_KEY_SIZE + 1
                )

            if len(key_data) > MAX_PUBLIC_KEY_SIZE:
                raise ValueError(
                    "Public key exceeds the size limit."
                )

            public_key = (
                serialization.load_pem_public_key(
                    key_data
                )
            )

        except (
            OSError,
            ValueError,
            TypeError,
            UnsupportedAlgorithm,
        ):
            raise AuthenticationConfigurationError(
                "Unable to load the trusted public key."
            ) from None

        if (
            not isinstance(public_key, RSAPublicKey)
            or public_key.key_size < 2048
        ):
            raise AuthenticationConfigurationError(
                "An RSA public key of at least "
                "2048 bits is required."
            )

        self.public_key = public_key

    def verify(
        self,
        token: str,
    ) -> Principal:

        if (
            not isinstance(token, str)
            or not token
            or len(token) > MAX_TOKEN_LENGTH
        ):
            raise AuthenticationError(
                "Invalid access token."
            )

        try:
            header = jwt.get_unverified_header(
                token
            )

            if header.get("alg") != "RS256":
                raise AuthenticationError(
                    "Invalid access token."
                )

            if header.get("typ") not in {
                "at+jwt",
                "application/at+jwt",
            }:
                raise AuthenticationError(
                    "Invalid access token type."
                )

            if any(
                name in header
                for name in (
                    "crit",
                    "jku",
                    "jwk",
                    "x5u",
                )
            ):
                raise AuthenticationError(
                    "Unsupported token header."
                )

            claims = jwt.decode(
                token,
                self.public_key,
                algorithms=["RS256"],
                issuer=self.settings.issuer,
                audience=self.settings.audience,
                options={
                    "require": [
                        "iss",
                        "sub",
                        "aud",
                        "exp",
                        "iat",
                    ],
                },
            )

        except (
            jwt.PyJWTError,
            ValueError,
            TypeError,
            OverflowError,
        ):
            raise AuthenticationError(
                "Invalid or expired access token."
            ) from None

        subject = claims.get("sub")

        if (
            not isinstance(subject, str)
            or not subject.strip()
            or len(subject) > 255
        ):
            raise AuthenticationError(
                "Invalid token subject."
            )

        issued_at = claims.get("iat")
        expires_at = claims.get("exp")

        if (
            type(issued_at) is not int
            or type(expires_at) is not int
            or expires_at <= issued_at
            or (
                expires_at - issued_at
                > self.settings.max_token_lifetime_seconds
            )
        ):
            raise AuthenticationError(
                "Invalid access token lifetime."
            )

        scope = claims.get("scope", "")

        if not isinstance(scope, str):
            raise AuthenticationError(
                "Invalid access token scope."
            )

        scopes = tuple(
            sorted(set(scope.split()))
        )

        if REQUIRED_ACCESS_SCOPE not in scopes:
            raise InsufficientScopeError(
                "BI access scope is required."
            )

        return Principal(
            issuer=self.settings.issuer,
            subject=subject,
            scopes=scopes,
        )


bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BusinessIntelligenceAccessToken",
)


def require_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> Principal:
    """Require an authenticated BI user."""

    verifier = getattr(
        request.app.state,
        "access_token_verifier",
        None,
    )

    if not isinstance(
        verifier,
        AccessTokenVerifier,
    ):
        raise HTTPException(
            status_code=503,
            detail="Authentication is unavailable.",
        )

    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or len(
            request.headers.getlist("authorization")
        ) != 1
    ):
        raise HTTPException(
            status_code=401,
            detail="Authentication is required.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    try:
        return verifier.verify(
            credentials.credentials
        )

    except InsufficientScopeError:
        raise HTTPException(
            status_code=403,
            detail="Insufficient access permissions.",
            headers={
                "WWW-Authenticate": (
                    'Bearer error="insufficient_scope"'
                ),
            },
        ) from None

    except AuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token.",
            headers={
                "WWW-Authenticate": (
                    'Bearer error="invalid_token"'
                ),
            },
        ) from None

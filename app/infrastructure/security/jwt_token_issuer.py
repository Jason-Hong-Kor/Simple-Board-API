from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt import InvalidTokenError

from app.domain.errors import Unauthenticated
from app.domain.ports.token_issuer import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    IssuedToken,
    TokenClaims,
)
from app.infrastructure.config import Settings

JWT_ALGORITHM = "HS256"


class JwtTokenIssuer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def issue_access_token(self, user_id: int) -> IssuedToken:
        return self._issue(user_id, ACCESS_TOKEN_TYPE, self._settings.access_token_expire_minutes)

    def issue_refresh_token(self, user_id: int) -> IssuedToken:
        return self._issue(user_id, REFRESH_TOKEN_TYPE, self._settings.refresh_token_expire_minutes)

    def decode(self, token: str, *, verify_expiration: bool) -> TokenClaims:
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret,
                algorithms=[JWT_ALGORITHM],
                options={
                    "verify_exp": verify_expiration,
                    "require": ["exp", "sub", "jti", "tokenType"],
                },
            )
            expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
            return TokenClaims(
                user_id=int(payload["sub"]),
                jti=str(payload["jti"]),
                expires_at=expires_at,
                token_type=str(payload["tokenType"]),
            )
        except (InvalidTokenError, KeyError, TypeError, ValueError):
            raise Unauthenticated() from None

    def _issue(self, user_id: int, token_type: str, expire_minutes: int) -> IssuedToken:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=expire_minutes)
        jti = str(uuid4())
        payload = {
            "sub": str(user_id),
            "jti": jti,
            "exp": expires_at,
            "tokenType": token_type,
        }
        token = jwt.encode(payload, self._settings.jwt_secret, algorithm=JWT_ALGORITHM)
        return IssuedToken(
            token=token,
            user_id=user_id,
            jti=jti,
            expires_at=expires_at,
            token_type=token_type,
        )

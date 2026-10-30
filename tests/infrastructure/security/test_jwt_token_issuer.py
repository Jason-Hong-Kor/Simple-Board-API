from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.domain.errors import Unauthenticated
from app.infrastructure.config import Settings
from app.infrastructure.security.jwt_token_issuer import JwtTokenIssuer

pytestmark = pytest.mark.unit


def _issuer() -> JwtTokenIssuer:
    return JwtTokenIssuer(
        Settings(
            jwt_secret="0123456789abcdef0123456789abcdef",
            access_token_expire_minutes=5,
            refresh_token_expire_minutes=60,
        )
    )


def test_jwt_issuer_sets_access_and_refresh_expiry() -> None:
    issuer = _issuer()
    access = issuer.issue_access_token(3)
    refresh = issuer.issue_refresh_token(3)
    now = datetime.now(timezone.utc)

    access_claims = issuer.decode(access.token, verify_expiration=True)
    refresh_claims = issuer.decode(refresh.token, verify_expiration=True)
    assert access_claims.token_type == "access"
    assert refresh_claims.token_type == "refresh"
    assert 295 <= (access.expires_at - now).total_seconds() <= 300
    assert 3595 <= (refresh.expires_at - now).total_seconds() <= 3600


def test_jwt_issuer_rejects_a_tampered_token() -> None:
    issuer = _issuer()
    token = issuer.issue_access_token(3).token

    with pytest.raises(Unauthenticated):
        issuer.decode(token + "x", verify_expiration=True)


def test_jwt_issuer_rejects_a_token_missing_required_claims() -> None:
    issuer = _issuer()
    secret = "0123456789abcdef0123456789abcdef"
    incomplete = jwt.encode(
        {"sub": "3", "exp": datetime.now(timezone.utc) + timedelta(minutes=5), "tokenType": "access"},
        secret,
        algorithm="HS256",
    )

    with pytest.raises(Unauthenticated):
        issuer.decode(incomplete, verify_expiration=True)

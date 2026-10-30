from app.application.auth.revocation import revoke_until_expiry
from app.domain.errors import Unauthenticated
from app.domain.ports.token_issuer import ACCESS_TOKEN_TYPE, REFRESH_TOKEN_TYPE, TokenIssuer
from app.domain.ports.token_revocation_store import TokenRevocationStore


class Logout:
    def __init__(self, token_issuer: TokenIssuer, revocations: TokenRevocationStore) -> None:
        self._token_issuer = token_issuer
        self._revocations = revocations

    def execute(self, access_token: str, refresh_token: str) -> None:
        access_claims = self._token_issuer.decode(access_token, verify_expiration=False)
        if access_claims.token_type != ACCESS_TOKEN_TYPE:
            raise Unauthenticated()
        refresh_claims = self._token_issuer.decode(refresh_token, verify_expiration=True)
        if refresh_claims.token_type != REFRESH_TOKEN_TYPE or self._revocations.is_revoked(refresh_claims.jti):
            raise Unauthenticated()
        if access_claims.user_id != refresh_claims.user_id:
            raise Unauthenticated()
        revoke_until_expiry(self._revocations, access_claims.jti, access_claims.expires_at)
        revoke_until_expiry(self._revocations, refresh_claims.jti, refresh_claims.expires_at)

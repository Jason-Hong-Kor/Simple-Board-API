from app.application.auth.revocation import consume_until_expiry
from app.application.auth.token_pair import TokenPair, issue_token_pair
from app.domain.errors import Unauthenticated
from app.domain.ports.token_issuer import REFRESH_TOKEN_TYPE, TokenIssuer
from app.domain.ports.token_revocation_store import TokenRevocationStore


class RefreshTokens:
    def __init__(
        self,
        token_issuer: TokenIssuer,
        revocations: TokenRevocationStore,
        access_token_expires_in: int,
        refresh_token_expires_in: int,
    ) -> None:
        self._token_issuer = token_issuer
        self._revocations = revocations
        self._access_token_expires_in = access_token_expires_in
        self._refresh_token_expires_in = refresh_token_expires_in

    def execute(self, refresh_token: str) -> TokenPair:
        claims = self._token_issuer.decode(refresh_token, verify_expiration=True)
        if claims.token_type != REFRESH_TOKEN_TYPE:
            raise Unauthenticated()
        if not consume_until_expiry(self._revocations, claims.jti, claims.expires_at):
            raise Unauthenticated()
        return issue_token_pair(
            self._token_issuer,
            claims.user_id,
            self._access_token_expires_in,
            self._refresh_token_expires_in,
        )

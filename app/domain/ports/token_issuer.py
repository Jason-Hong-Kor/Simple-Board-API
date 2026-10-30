from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"


@dataclass(frozen=True)
class IssuedToken:
    token: str
    user_id: int
    jti: str
    expires_at: datetime
    token_type: str


@dataclass(frozen=True)
class TokenClaims:
    user_id: int
    jti: str
    expires_at: datetime
    token_type: str


class TokenIssuer(Protocol):
    def issue_access_token(self, user_id: int) -> IssuedToken: ...

    def issue_refresh_token(self, user_id: int) -> IssuedToken: ...

    def decode(self, token: str, *, verify_expiration: bool) -> TokenClaims: ...

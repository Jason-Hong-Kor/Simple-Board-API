from dataclasses import dataclass

from app.domain.ports.token_issuer import TokenIssuer

BEARER_TOKEN_TYPE = "bearer"


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str
    access_token_expires_in: int
    refresh_token_expires_in: int


def issue_token_pair(
    token_issuer: TokenIssuer,
    user_id: int,
    access_token_expires_in: int,
    refresh_token_expires_in: int,
) -> TokenPair:
    access_token = token_issuer.issue_access_token(user_id)
    refresh_token = token_issuer.issue_refresh_token(user_id)
    return TokenPair(
        access_token=access_token.token,
        refresh_token=refresh_token.token,
        token_type=BEARER_TOKEN_TYPE,
        access_token_expires_in=access_token_expires_in,
        refresh_token_expires_in=refresh_token_expires_in,
    )

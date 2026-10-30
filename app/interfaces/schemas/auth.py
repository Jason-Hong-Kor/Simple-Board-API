from typing import Annotated

from pydantic import AfterValidator, Field

from app.application.auth.token_pair import TokenPair
from app.interfaces.schemas.common import ApiSchema
from app.interfaces.schemas.user import MAX_PASSWORD_LENGTH, Email, within_bcrypt_byte_limit


class LoginRequest(ApiSchema):
    email: Email
    password: Annotated[
        str,
        Field(min_length=1, max_length=MAX_PASSWORD_LENGTH),
        AfterValidator(within_bcrypt_byte_limit),
    ]


class RefreshTokenRequest(ApiSchema):
    refresh_token: str = Field(min_length=1)


class LogoutRequest(ApiSchema):
    refresh_token: str = Field(min_length=1)


class TokenResponse(ApiSchema):
    access_token: str
    refresh_token: str
    token_type: str
    access_token_expires_in: int
    refresh_token_expires_in: int

    @classmethod
    def from_pair(cls, pair: TokenPair) -> "TokenResponse":
        return cls(
            access_token=pair.access_token,
            refresh_token=pair.refresh_token,
            token_type=pair.token_type,
            access_token_expires_in=pair.access_token_expires_in,
            refresh_token_expires_in=pair.refresh_token_expires_in,
        )

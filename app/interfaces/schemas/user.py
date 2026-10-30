from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field, field_serializer

from app.domain.entities.user import User
from app.interfaces.schemas.common import ApiSchema, utc_iso

EMAIL_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?"
EMAIL_PATTERN = rf"^[A-Za-z0-9._%+\-]+@{EMAIL_LABEL}(?:\.{EMAIL_LABEL})*\.[A-Za-z]{{2,63}}$"
MAX_EMAIL_LENGTH = 255
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 20
# bcrypt는 72바이트를 넘는 입력을 거부한다. 글자 수 상한만으로는 멀티바이트 문자를 막지 못한다.
MAX_PASSWORD_BYTES = 72
MIN_FULLNAME_LENGTH = 2
MAX_FULLNAME_LENGTH = 20


def within_bcrypt_byte_limit(password: str) -> str:
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"비밀번호는 UTF-8 기준 {MAX_PASSWORD_BYTES}바이트 이하여야 합니다.")
    return password


Email = Annotated[
    str,
    Field(max_length=MAX_EMAIL_LENGTH, pattern=EMAIL_PATTERN, examples=["user@example.com"]),
]
Password = Annotated[
    str,
    Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH),
    AfterValidator(within_bcrypt_byte_limit),
]
FullName = Annotated[str, Field(min_length=MIN_FULLNAME_LENGTH, max_length=MAX_FULLNAME_LENGTH)]


class SignUpRequest(ApiSchema):
    email: Email
    password: Password
    fullname: FullName


class UserResponse(ApiSchema):
    id: int
    email: Email
    fullname: FullName
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        return utc_iso(value)

    @classmethod
    def from_entity(cls, user: User) -> "UserResponse":
        return cls(id=user.id or 0, email=user.email, fullname=user.fullname, created_at=user.created_at)

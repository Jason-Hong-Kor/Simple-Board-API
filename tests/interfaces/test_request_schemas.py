import pytest
from pydantic import ValidationError

from app.interfaces.schemas.auth import LoginRequest
from app.interfaces.schemas.board import UpdateBoardRequest
from app.interfaces.schemas.post import UpdatePostRequest
from app.interfaces.schemas.user import SignUpRequest

pytestmark = pytest.mark.unit


def test_email_schema_uses_a_readable_example() -> None:
    email = SignUpRequest.model_json_schema()["properties"]["email"]

    assert email["examples"] == ["user@example.com"]
    assert email["pattern"]


def test_login_request_accepts_a_short_password() -> None:
    body = LoginRequest.model_validate({"email": "user@example.com", "password": "short"})

    assert body.password == "short"


@pytest.mark.parametrize(
    "email",
    ["user@example.com", "a+b@ex.com", "user@ex.company", "first.last@mail.example.co.kr", "x_y-z@sub-domain.io"],
)
def test_email_pattern_accepts_common_addresses(email: str) -> None:
    body = SignUpRequest.model_validate({"email": email, "password": "password12", "fullname": "홍길동"})

    assert body.email == email


@pytest.mark.parametrize(
    "email",
    ["not-an-email", "user@", "@example.com", "user@example", "user@-example.com", "user@example.c", "a b@ex.com"],
)
def test_email_pattern_rejects_malformed_addresses(email: str) -> None:
    with pytest.raises(ValidationError):
        SignUpRequest.model_validate({"email": email, "password": "password12", "fullname": "홍길동"})


def test_password_over_72_bytes_is_rejected_even_within_20_characters() -> None:
    with pytest.raises(ValidationError):
        SignUpRequest.model_validate({"email": "a@ex.com", "password": "😀" * 19, "fullname": "홍길동"})
    with pytest.raises(ValidationError):
        LoginRequest.model_validate({"email": "a@ex.com", "password": "😀" * 19})


def test_password_at_72_bytes_is_accepted() -> None:
    body = SignUpRequest.model_validate({"email": "a@ex.com", "password": "😀" * 18, "fullname": "홍길동"})

    assert len(body.password.encode("utf-8")) == 72


def test_patch_null_is_rejected() -> None:
    with pytest.raises(ValidationError):
        UpdateBoardRequest.model_validate({"name": None})
    with pytest.raises(ValidationError):
        UpdatePostRequest.model_validate({"content": None})

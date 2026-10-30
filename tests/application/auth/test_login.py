import pytest

from app.application.auth.login import Login
from app.application.user.sign_up import SignUp
from app.domain.errors import InvalidCredentials
from tests.support.fakes import FakePasswordHasher, FakeTokenIssuer, FakeUserRepository

pytestmark = pytest.mark.unit


def _login(users: FakeUserRepository, tokens: FakeTokenIssuer) -> Login:
    return Login(users, FakePasswordHasher(), tokens, access_token_expires_in=300, refresh_token_expires_in=3600)


def test_login_returns_access_and_refresh_tokens() -> None:
    users = FakeUserRepository()
    SignUp(users, FakePasswordHasher()).execute("user@example.com", "password12", "홍길동")
    tokens = FakeTokenIssuer()

    pair = _login(users, tokens).execute("user@example.com", "password12")

    assert pair.access_token != pair.refresh_token
    assert pair.token_type == "bearer"
    assert pair.access_token_expires_in == 300
    assert pair.refresh_token_expires_in == 3600
    assert tokens.decode(pair.access_token, verify_expiration=True).token_type == "access"
    assert tokens.decode(pair.refresh_token, verify_expiration=True).token_type == "refresh"


def test_login_rejects_wrong_password() -> None:
    users = FakeUserRepository()
    hasher = FakePasswordHasher()
    SignUp(users, hasher).execute("user@example.com", "password12", "홍길동")

    with pytest.raises(InvalidCredentials):
        Login(users, hasher, FakeTokenIssuer(), access_token_expires_in=300, refresh_token_expires_in=3600).execute(
            "user@example.com", "wrong-password"
        )

    assert hasher.dummy_verifications == 0


def test_login_rejects_unknown_email_after_a_dummy_verify() -> None:
    hasher = FakePasswordHasher()

    with pytest.raises(InvalidCredentials):
        Login(
            FakeUserRepository(),
            hasher,
            FakeTokenIssuer(),
            access_token_expires_in=300,
            refresh_token_expires_in=3600,
        ).execute("missing@example.com", "password12")

    assert hasher.dummy_verifications == 1

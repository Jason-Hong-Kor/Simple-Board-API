import pytest

from app.application.auth.login import Login
from app.application.auth.logout import Logout
from app.application.user.sign_up import SignUp
from app.domain.errors import Unauthenticated
from tests.support.fakes import FakePasswordHasher, FakeRevocationStore, FakeTokenIssuer, FakeUserRepository

pytestmark = pytest.mark.unit


def _pair(tokens: FakeTokenIssuer, email: str = "user@example.com"):
    users = FakeUserRepository()
    SignUp(users, FakePasswordHasher()).execute(email, "password12", "홍길동")
    return Login(
        users, FakePasswordHasher(), tokens, access_token_expires_in=300, refresh_token_expires_in=3600
    ).execute(email, "password12")


def test_logout_revokes_both_tokens() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    pair = _pair(tokens)

    Logout(tokens, revocations).execute(pair.access_token, pair.refresh_token)

    access = tokens.decode(pair.access_token, verify_expiration=False)
    refresh = tokens.decode(pair.refresh_token, verify_expiration=False)
    assert revocations.is_revoked(access.jti)
    assert revocations.is_revoked(refresh.jti)


def test_logout_accepts_expired_access_token_for_the_same_user() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    pair = _pair(tokens)
    tokens.expire(pair.access_token)

    Logout(tokens, revocations).execute(pair.access_token, pair.refresh_token)

    access = tokens.decode(pair.access_token, verify_expiration=False)
    assert access.jti not in revocations.revoked
    assert revocations.is_revoked(tokens.decode(pair.refresh_token, verify_expiration=False).jti)


def test_logout_rejects_expired_refresh_token_or_mismatched_user() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    users = FakeUserRepository()
    hasher = FakePasswordHasher()
    SignUp(users, hasher).execute("first@example.com", "password12", "하나")
    SignUp(users, hasher).execute("second@example.com", "password12", "둘")
    login = Login(users, hasher, tokens, access_token_expires_in=300, refresh_token_expires_in=3600)
    first = login.execute("first@example.com", "password12")
    second = login.execute("second@example.com", "password12")
    tokens.expire(first.refresh_token)

    with pytest.raises(Unauthenticated):
        Logout(tokens, revocations).execute(first.access_token, first.refresh_token)
    with pytest.raises(Unauthenticated):
        Logout(tokens, revocations).execute(first.access_token, second.refresh_token)

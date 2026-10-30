import threading

import pytest

from app.application.auth.login import Login
from app.application.auth.refresh_tokens import RefreshTokens
from app.application.user.sign_up import SignUp
from app.domain.errors import Unauthenticated
from tests.support.fakes import FakePasswordHasher, FakeRevocationStore, FakeTokenIssuer, FakeUserRepository

pytestmark = pytest.mark.unit


def _refresh(tokens: FakeTokenIssuer, revocations: FakeRevocationStore) -> RefreshTokens:
    return RefreshTokens(tokens, revocations, access_token_expires_in=300, refresh_token_expires_in=3600)


def _pair(tokens: FakeTokenIssuer):
    users = FakeUserRepository()
    SignUp(users, FakePasswordHasher()).execute("user@example.com", "password12", "홍길동")
    return Login(
        users, FakePasswordHasher(), tokens, access_token_expires_in=300, refresh_token_expires_in=3600
    ).execute("user@example.com", "password12")


def test_refresh_rotates_both_tokens_and_revokes_the_previous_refresh_token() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    original = _pair(tokens)

    refreshed = _refresh(tokens, revocations).execute(original.refresh_token)

    assert refreshed.access_token != original.access_token
    assert refreshed.refresh_token != original.refresh_token
    previous = tokens.decode(original.refresh_token, verify_expiration=True)
    assert revocations.is_revoked(previous.jti)
    with pytest.raises(Unauthenticated):
        _refresh(tokens, revocations).execute(original.refresh_token)


def test_refresh_rejects_expired_or_access_token() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    original = _pair(tokens)
    tokens.expire(original.refresh_token)

    with pytest.raises(Unauthenticated):
        _refresh(tokens, revocations).execute(original.refresh_token)
    with pytest.raises(Unauthenticated):
        _refresh(tokens, revocations).execute(original.access_token)


def test_concurrent_refresh_succeeds_only_once() -> None:
    tokens = FakeTokenIssuer()
    revocations = FakeRevocationStore()
    original = _pair(tokens)
    use_case = _refresh(tokens, revocations)
    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    outcome_lock = threading.Lock()

    def run() -> None:
        barrier.wait()
        try:
            use_case.execute(original.refresh_token)
            result = "ok"
        except Unauthenticated:
            result = "denied"
        except Exception as exc:
            result = f"error:{type(exc).__name__}"
        with outcome_lock:
            outcomes.append(result)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["denied", "ok"]

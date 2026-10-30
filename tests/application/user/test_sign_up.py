import pytest

from app.application.user.sign_up import SignUp
from app.domain.errors import EmailAlreadyExists
from tests.support.fakes import FakePasswordHasher, FakeUserRepository

pytestmark = pytest.mark.unit


def test_sign_up_stores_salt_and_hash_without_plain_password() -> None:
    users = FakeUserRepository()
    created = SignUp(users, FakePasswordHasher()).execute("User@Example.com", "password12", "홍길동")

    assert created.email == "user@example.com"
    assert created.password_salt == "salt-password12"
    assert created.password_hash == "hash-password12"
    assert "password12" not in (created.password_salt, created.fullname)


def test_sign_up_rejects_duplicate_email() -> None:
    users = FakeUserRepository()
    use_case = SignUp(users, FakePasswordHasher())
    use_case.execute("user@example.com", "password12", "홍길동")

    with pytest.raises(EmailAlreadyExists):
        use_case.execute("USER@example.com", "password12", "다른이름")

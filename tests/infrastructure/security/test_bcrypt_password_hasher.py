import pytest

from app.infrastructure.security.bcrypt_password_hasher import BcryptPasswordHasher

pytestmark = pytest.mark.unit


def test_bcrypt_hasher_stores_distinct_salt_and_verifies_with_that_salt() -> None:
    hasher = BcryptPasswordHasher()

    first_salt, first_hash = hasher.hash_password("password12")
    second_salt, second_hash = hasher.hash_password("password12")

    assert first_salt != second_salt
    assert first_hash != second_hash
    assert "password12" not in first_hash
    assert hasher.verify("password12", first_salt, first_hash)
    assert not hasher.verify("password12", second_salt, first_hash)
    assert not hasher.verify("other-password", first_salt, first_hash)
    hasher.verify_dummy("password12")

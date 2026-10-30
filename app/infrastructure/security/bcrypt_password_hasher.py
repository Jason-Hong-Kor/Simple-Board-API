import hmac

import bcrypt

BCRYPT_ROUNDS = 12


class BcryptPasswordHasher:
    def __init__(self) -> None:
        self._dummy_salt, self._dummy_hash = self.hash_password("dummy-password")

    def hash_password(self, plain_password: str) -> tuple[str, str]:
        salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
        password_hash = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
        return salt.decode("utf-8"), password_hash.decode("utf-8")

    def verify(self, plain_password: str, salt: str, password_hash: str) -> bool:
        try:
            calculated = bcrypt.hashpw(plain_password.encode("utf-8"), salt.encode("utf-8"))
        except ValueError:
            return False
        return hmac.compare_digest(calculated, password_hash.encode("utf-8"))

    def verify_dummy(self, plain_password: str) -> None:
        self.verify(plain_password, self._dummy_salt, self._dummy_hash)

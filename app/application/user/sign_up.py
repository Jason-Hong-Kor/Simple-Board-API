from datetime import datetime, timezone

from app.domain.entities.user import User
from app.domain.errors import EmailAlreadyExists
from app.domain.ports.password_hasher import PasswordHasher
from app.domain.ports.repositories import UserRepository


class SignUp:
    def __init__(self, users: UserRepository, password_hasher: PasswordHasher) -> None:
        self._users = users
        self._password_hasher = password_hasher

    def execute(self, email: str, password: str, fullname: str) -> User:
        normalized_email = email.strip().lower()
        if self._users.get_by_email(normalized_email) is not None:
            raise EmailAlreadyExists()
        salt, password_hash = self._password_hasher.hash_password(password)
        user = User(
            id=None,
            email=normalized_email,
            password_salt=salt,
            password_hash=password_hash,
            fullname=fullname,
            created_at=datetime.now(timezone.utc),
        )
        return self._users.add(user)

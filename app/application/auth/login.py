from app.application.auth.token_pair import TokenPair, issue_token_pair
from app.domain.errors import InvalidCredentials
from app.domain.ports.password_hasher import PasswordHasher
from app.domain.ports.repositories import UserRepository
from app.domain.ports.token_issuer import TokenIssuer


class Login:
    def __init__(
        self,
        users: UserRepository,
        password_hasher: PasswordHasher,
        token_issuer: TokenIssuer,
        access_token_expires_in: int,
        refresh_token_expires_in: int,
    ) -> None:
        self._users = users
        self._password_hasher = password_hasher
        self._token_issuer = token_issuer
        self._access_token_expires_in = access_token_expires_in
        self._refresh_token_expires_in = refresh_token_expires_in

    def execute(self, email: str, password: str) -> TokenPair:
        user = self._users.get_by_email(email.strip().lower())
        if user is None or user.id is None:
            self._password_hasher.verify_dummy(password)
            raise InvalidCredentials()
        password_matches = self._password_hasher.verify(password, user.password_salt, user.password_hash)
        if not password_matches:
            raise InvalidCredentials()
        return issue_token_pair(
            self._token_issuer,
            user.id,
            self._access_token_expires_in,
            self._refresh_token_expires_in,
        )

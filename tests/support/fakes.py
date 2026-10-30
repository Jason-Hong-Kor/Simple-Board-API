import hmac
import threading
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.domain.entities.board import Board, BoardSort
from app.domain.entities.post import Post
from app.domain.entities.user import User
from app.domain.errors import BoardNameAlreadyExists, EmailAlreadyExists, Unauthenticated
from app.domain.ports.token_issuer import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    IssuedToken,
    TokenClaims,
)


class FakeUserRepository:
    def __init__(self) -> None:
        self._users: dict[int, User] = {}
        self._sequence = 0

    def add(self, user: User) -> User:
        if any(item.email == user.email for item in self._users.values()):
            raise EmailAlreadyExists()
        self._sequence += 1
        saved = replace(user, id=self._sequence)
        self._users[saved.id] = saved
        return saved

    def get_by_email(self, email: str) -> User | None:
        return next((item for item in self._users.values() if item.email == email), None)

    def get_by_id(self, user_id: int) -> User | None:
        return self._users.get(user_id)


class FakePasswordHasher:
    def __init__(self) -> None:
        self.dummy_verifications = 0

    def hash_password(self, plain_password: str) -> tuple[str, str]:
        return f"salt-{plain_password}", f"hash-{plain_password}"

    def verify(self, plain_password: str, salt: str, password_hash: str) -> bool:
        expected_salt, expected_hash = self.hash_password(plain_password)
        return hmac.compare_digest(salt, expected_salt) and hmac.compare_digest(password_hash, expected_hash)

    def verify_dummy(self, plain_password: str) -> None:
        self.dummy_verifications += 1
        self.verify(plain_password, "dummy-salt", "dummy-hash")


class FakeTokenIssuer:
    def __init__(self) -> None:
        self._issued: dict[str, IssuedToken] = {}
        self._sequence = 0

    def issue_access_token(self, user_id: int) -> IssuedToken:
        return self._issue(user_id, ACCESS_TOKEN_TYPE, 300)

    def issue_refresh_token(self, user_id: int) -> IssuedToken:
        return self._issue(user_id, REFRESH_TOKEN_TYPE, 3600)

    def decode(self, token: str, *, verify_expiration: bool) -> TokenClaims:
        issued = self._issued.get(token)
        if issued is None:
            raise Unauthenticated()
        if verify_expiration and issued.expires_at <= datetime.now(timezone.utc):
            raise Unauthenticated()
        return TokenClaims(
            user_id=issued.user_id,
            jti=issued.jti,
            expires_at=issued.expires_at,
            token_type=issued.token_type,
        )

    def expire(self, token: str) -> None:
        issued = self._issued[token]
        self._issued[token] = replace(issued, expires_at=datetime.now(timezone.utc) - timedelta(seconds=5))

    def _issue(self, user_id: int, token_type: str, ttl_seconds: int) -> IssuedToken:
        self._sequence += 1
        issued = IssuedToken(
            token=f"token-{self._sequence}",
            user_id=user_id,
            jti=f"jti-{self._sequence}",
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds),
            token_type=token_type,
        )
        self._issued[issued.token] = issued
        return issued


class FakeRevocationStore:
    def __init__(self) -> None:
        self.revoked: dict[str, int] = {}
        self._lock = threading.Lock()

    def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        with self._lock:
            self.revoked[jti] = ttl_seconds

    def is_revoked(self, jti: str) -> bool:
        with self._lock:
            return jti in self.revoked

    def try_revoke(self, jti: str, ttl_seconds: int) -> bool:
        if ttl_seconds <= 0:
            return False
        with self._lock:
            if jti in self.revoked:
                return False
            self.revoked[jti] = ttl_seconds
            return True


class FakeBoardRepository:
    def __init__(self) -> None:
        self._boards: dict[int, Board] = {}
        self._sequence = 0

    def add(self, board: Board) -> Board:
        self._ensure_unique_name(board)
        self._sequence += 1
        saved = replace(board, id=self._sequence)
        self._boards[saved.id] = saved
        return saved

    def get_by_id(self, board_id: int) -> Board | None:
        return self._boards.get(board_id)

    def update(self, board: Board) -> Board:
        if board.id is None:
            raise KeyError("board id가 없습니다.")
        self._ensure_unique_name(board)
        self._boards[board.id] = board
        return board

    def list_visible(self, viewer_id: int, sort: BoardSort, limit: int, offset: int) -> tuple[list[Board], int]:
        rows = [
            board
            for board in self._boards.values()
            if board.deleted_at is None and (board.public or board.owner_id == viewer_id)
        ]
        if sort is BoardSort.POST_COUNT:
            ordered = sorted(rows, key=lambda item: (item.post_count, item.id or 0), reverse=True)
            return ordered[offset : offset + limit], len(ordered)
        return _page(rows, limit, offset)

    def _ensure_unique_name(self, board: Board) -> None:
        if board.deleted_at is not None:
            return
        if any(
            item.name == board.name and item.deleted_at is None and item.id != board.id
            for item in self._boards.values()
        ):
            raise BoardNameAlreadyExists()


class FakePostRepository:
    def __init__(self) -> None:
        self._posts: dict[int, Post] = {}
        self._sequence = 0

    def add(self, post: Post) -> Post:
        self._sequence += 1
        saved = replace(post, id=self._sequence)
        self._posts[saved.id] = saved
        return saved

    def get_by_id(self, post_id: int) -> Post | None:
        return self._posts.get(post_id)

    def update(self, post: Post) -> Post:
        if post.id is None:
            raise KeyError("post id가 없습니다.")
        self._posts[post.id] = post
        return post

    def list_by_board(self, board_id: int, limit: int, offset: int) -> tuple[list[Post], int]:
        rows = [
            post
            for post in self._posts.values()
            if post.board_id == board_id and post.deleted_at is None
        ]
        return _page(rows, limit, offset)


def _page(rows: list, limit: int, offset: int) -> tuple[list, int]:
    ordered = sorted(rows, key=lambda item: (item.created_at, item.id or 0), reverse=True)
    return ordered[offset : offset + limit], len(ordered)

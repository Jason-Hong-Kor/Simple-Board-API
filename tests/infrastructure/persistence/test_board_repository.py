from datetime import datetime, timezone

import pytest

from app.domain.entities.board import Board, BoardSort
from app.domain.entities.user import User
from app.domain.errors import BoardNameAlreadyExists, NotFound
from app.infrastructure.cache.keys import board_cache_key, board_version_key
from app.infrastructure.persistence.board_repository import SqlBoardRepository
from app.infrastructure.persistence.user_repository import SqlUserRepository

pytestmark = pytest.mark.integration


def test_public_board_cache_is_filled_on_read_and_removed_on_write(db_session, app) -> None:
    user = _user(db_session, "owner@example.com")
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    board = repository.add(
        Board(
            id=None,
            owner_id=user.id,
            name="공개",
            public=True,
            created_at=_now(),
            updated_at=_now(),
        )
    )
    redis = app.state.redis

    assert redis.exists(board_cache_key(board.id, 0)) == 0
    repository.get_by_id(board.id)
    assert redis.exists(board_cache_key(board.id, 0)) == 1
    assert 0 < redis.ttl(board_cache_key(board.id, 0)) <= 600

    board.name = "수정"
    repository.update(board)

    assert int(redis.get(board_version_key(board.id))) == 1
    loaded = repository.get_by_id(board.id)
    assert loaded is not None
    assert loaded.name == "수정"
    assert redis.exists(board_cache_key(board.id, 1)) == 1


def test_private_board_and_owner_list_are_not_stored_in_the_public_cache(db_session, app) -> None:
    user = _user(db_session, "owner@example.com")
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    board = repository.add(
        Board(
            id=None,
            owner_id=user.id,
            name="비공개",
            public=False,
            created_at=_now(),
            updated_at=_now(),
        )
    )

    repository.get_by_id(board.id)
    repository.list_visible(user.id, BoardSort.LATEST, limit=20, offset=0)

    assert app.state.redis.exists(board_cache_key(board.id, 0)) == 0
    assert app.state.redis.keys("boards:public:v*:*") == []


def test_board_list_is_not_stored_in_redis(db_session, app) -> None:
    user = _user(db_session, "owner@example.com")
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    repository.add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )

    repository.list_visible(user.id, BoardSort.LATEST, limit=20, offset=0)
    repository.list_visible(user.id, BoardSort.POST_COUNT, limit=20, offset=0)

    assert app.state.redis.keys("boards:public:*") == []


def test_private_switch_ignores_a_stale_public_cache_write(db_session, app) -> None:
    user = _user(db_session, "owner@example.com")
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    board = repository.add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )
    repository.get_by_id(board.id)
    stale = app.state.redis.get(board_cache_key(board.id, 0))

    board.public = False
    repository.update(board)
    app.state.redis.set(board_cache_key(board.id, 0), stale)

    loaded = repository.get_by_id(board.id)

    assert loaded is not None
    assert loaded.public is False
    assert app.state.redis.exists(board_cache_key(board.id, 1)) == 0


def test_update_missing_board_raises_not_found(db_session, app) -> None:
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    missing = Board(id=999999, owner_id=1, name="없음", public=True, created_at=_now(), updated_at=_now())

    with pytest.raises(NotFound):
        repository.update(missing)


def test_duplicate_active_name_is_rejected_and_the_session_stays_usable(db_session, app) -> None:
    user = _user(db_session, "owner@example.com")
    repository = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    repository.add(Board(id=None, owner_id=user.id, name="공지", public=True, created_at=_now(), updated_at=_now()))

    with pytest.raises(BoardNameAlreadyExists):
        repository.add(
            Board(id=None, owner_id=user.id, name="공지", public=False, created_at=_now(), updated_at=_now())
        )

    other = repository.add(
        Board(id=None, owner_id=user.id, name="자유", public=True, created_at=_now(), updated_at=_now())
    )
    assert other.id is not None


def _user(session, email: str) -> User:
    return SqlUserRepository(session).add(
        User(
            id=None,
            email=email,
            password_salt="salt",
            password_hash="hash",
            fullname="홍길동",
            created_at=_now(),
        )
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)

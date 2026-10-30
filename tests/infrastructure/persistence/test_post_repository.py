from datetime import datetime, timezone

import pytest

from app.domain.entities.board import Board
from app.domain.entities.post import Post
from app.domain.entities.user import User
from app.domain.errors import NotFound
from app.infrastructure.persistence.board_repository import SqlBoardRepository
from app.infrastructure.persistence.post_repository import SqlPostRepository
from app.infrastructure.persistence.user_repository import SqlUserRepository

pytestmark = pytest.mark.integration


def test_post_writes_drop_the_entity_key_and_raise_the_list_version(db_session, app) -> None:
    user = SqlUserRepository(db_session).add(
        User(id=None, email="author@example.com", password_salt="salt", password_hash="hash", fullname="작성자", created_at=_now())
    )
    board = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings).add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )
    repository = SqlPostRepository(db_session, app.state.read_cache, app.state.settings)
    redis = app.state.redis

    post = repository.add(
        Post(
            id=None,
            board_id=board.id,
            author_id=user.id,
            title="제목",
            content="본문",
            created_at=_now(),
            updated_at=_now(),
        )
    )

    assert redis.exists(f"post:{post.id}:v0") == 0
    assert int(redis.get(f"board:{board.id}:posts:version")) == 1
    repository.get_by_id(post.id)
    assert redis.exists(f"post:{post.id}:v0") == 1
    assert 0 < redis.ttl(f"post:{post.id}:v0") <= 300

    post.title = "수정"
    repository.update(post)
    assert int(redis.get(f"post:{post.id}:version")) == 1
    assert redis.exists(f"post:{post.id}:v1") == 0
    assert int(redis.get(f"board:{board.id}:posts:version")) == 2
    assert repository.get_by_id(post.id).title == "수정"

    post.deleted_at = _now()
    repository.update(post)
    assert int(redis.get(f"post:{post.id}:version")) == 2
    assert int(redis.get(f"board:{board.id}:posts:version")) == 3
    assert repository.get_by_id(post.id).deleted_at is not None


def test_board_post_count_follows_post_create_and_delete(db_session, app) -> None:
    user = SqlUserRepository(db_session).add(
        User(id=None, email="counter@example.com", password_salt="salt", password_hash="hash", fullname="작성자", created_at=_now())
    )
    boards = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    board = boards.add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )
    repository = SqlPostRepository(db_session, app.state.read_cache, app.state.settings)
    posts = [
        repository.add(
            Post(
                id=None,
                board_id=board.id,
                author_id=user.id,
                title=f"제목{index}",
                content="본문",
                created_at=_now(),
                updated_at=_now(),
            )
        )
        for index in range(2)
    ]
    assert boards.get_by_id(board.id).post_count == 2

    posts[0].deleted_at = _now()
    repository.update(posts[0])
    posts[0].title = "삭제 후 수정"
    repository.update(posts[0])

    assert boards.get_by_id(board.id).post_count == 1


def test_stale_post_cached_under_an_old_version_is_not_served(db_session, app) -> None:
    user = SqlUserRepository(db_session).add(
        User(id=None, email="racer@example.com", password_salt="salt", password_hash="hash", fullname="작성자", created_at=_now())
    )
    board = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings).add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )
    repository = SqlPostRepository(db_session, app.state.read_cache, app.state.settings)
    post = repository.add(
        Post(id=None, board_id=board.id, author_id=user.id, title="원본", content="본문", created_at=_now(), updated_at=_now())
    )
    post.deleted_at = _now()
    repository.update(post)

    # 삭제 직전에 DB를 읽은 요청이 늦게 옛 값을 이전 version 키에 써 넣은 상황
    app.state.redis.set(
        f"post:{post.id}:v0",
        '{"id": %d, "board_id": %d, "author_id": %d, "title": "원본", "content": "본문", '
        '"created_at": "2026-10-30T00:00:00+00:00", "updated_at": "2026-10-30T00:00:00+00:00", "deleted_at": null}'
        % (post.id, board.id, user.id),
        ex=300,
    )

    assert repository.get_by_id(post.id).deleted_at is not None

def test_post_key_remains_when_board_becomes_private(db_session, app) -> None:
    user = SqlUserRepository(db_session).add(
        User(id=None, email="owner@example.com", password_salt="salt", password_hash="hash", fullname="소유자", created_at=_now())
    )
    boards = SqlBoardRepository(db_session, app.state.read_cache, app.state.settings)
    board = boards.add(
        Board(id=None, owner_id=user.id, name="공개", public=True, created_at=_now(), updated_at=_now())
    )
    posts = SqlPostRepository(db_session, app.state.read_cache, app.state.settings)
    post = posts.add(
        Post(
            id=None,
            board_id=board.id,
            author_id=user.id,
            title="제목",
            content="본문",
            created_at=_now(),
            updated_at=_now(),
        )
    )
    posts.get_by_id(post.id)
    board.public = False
    boards.update(board)

    assert app.state.redis.exists(f"post:{post.id}:v0") == 1


def test_update_missing_post_raises_not_found(db_session, app) -> None:
    repository = SqlPostRepository(db_session, app.state.read_cache, app.state.settings)
    missing = Post(
        id=999999,
        board_id=1,
        author_id=1,
        title="없음",
        content="본문",
        created_at=_now(),
        updated_at=_now(),
    )

    with pytest.raises(NotFound):
        repository.update(missing)


def _now() -> datetime:
    return datetime.now(timezone.utc)

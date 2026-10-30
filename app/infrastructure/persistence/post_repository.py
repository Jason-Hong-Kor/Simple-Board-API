from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.domain.entities.post import Post as PostEntity
from app.domain.errors import NotFound
from app.infrastructure.cache.keys import (
    board_version_key,
    post_cache_key,
    post_list_key,
    post_version_key,
    posts_version_key,
)
from app.infrastructure.cache.redis_read_cache import RedisReadCache
from app.infrastructure.config import Settings
from app.infrastructure.persistence.datetimes import format_datetime, parse_datetime
from app.infrastructure.persistence.models import Board, Post


class SqlPostRepository:
    def __init__(self, session: Session, cache: RedisReadCache, settings: Settings) -> None:
        self._session = session
        self._cache = cache
        self._settings = settings

    def add(self, post: PostEntity) -> PostEntity:
        row = Post(
            board_id=post.board_id,
            author_id=post.author_id,
            title=post.title,
            content=post.content,
            created_at=post.created_at,
            updated_at=post.updated_at,
            deleted_at=post.deleted_at,
        )
        self._session.add(row)
        self._change_post_count(post.board_id, 1)
        self._session.commit()
        entity = self._to_entity(row)
        self._cache.increment(posts_version_key(entity.board_id))
        self._cache.increment(board_version_key(entity.board_id))
        return entity

    def get_by_id(self, post_id: int) -> PostEntity | None:
        version = self._cache.get_int(post_version_key(post_id))
        cache_key = post_cache_key(post_id, version)
        cached = self._cache.get_json(cache_key)
        if cached is not None:
            return self._from_payload(cached)
        row = self._session.get(Post, post_id)
        if row is None:
            return None
        entity = self._to_entity(row)
        if entity.deleted_at is None:
            self._cache.set_json(cache_key, self._to_payload(entity), self._settings.post_cache_ttl_seconds)
        return entity

    def update(self, post: PostEntity) -> PostEntity:
        row = self._session.get(Post, post.id)
        if row is None or post.id is None:
            raise NotFound()
        removed = row.deleted_at is None and post.deleted_at is not None
        row.title = post.title
        row.content = post.content
        row.updated_at = post.updated_at
        row.deleted_at = post.deleted_at
        if removed:
            self._change_post_count(row.board_id, -1)
        self._session.commit()
        entity = self._to_entity(row)
        if entity.id is not None:
            self._cache.increment(post_version_key(entity.id))
        self._cache.increment(posts_version_key(entity.board_id))
        if removed:
            self._cache.increment(board_version_key(entity.board_id))
        return entity

    def list_by_board(self, board_id: int, limit: int, offset: int) -> tuple[list[PostEntity], int]:
        version = self._cache.get_int(posts_version_key(board_id))
        cache_key = post_list_key(board_id, version, limit, offset)
        cached = self._cache.get_json(cache_key)
        if cached is not None:
            items = [self._from_payload(item) for item in cached["items"]]
            return items, int(cached["total"])
        items, total = self._query_board(board_id, limit, offset)
        payload = {"items": [self._to_payload(item) for item in items], "total": total}
        self._cache.set_json(cache_key, payload, self._settings.post_list_cache_ttl_seconds)
        return items, total

    def _change_post_count(self, board_id: int, delta: int) -> None:
        # 읽고 쓰지 않고 SQL 한 문장으로 더해, 동시에 글이 써져도 개수가 어긋나지 않는다.
        self._session.execute(
            update(Board).where(Board.id == board_id).values(post_count=Board.post_count + delta)
        )

    def _query_board(self, board_id: int, limit: int, offset: int) -> tuple[list[PostEntity], int]:
        condition = (Post.board_id == board_id, Post.deleted_at.is_(None))
        total = self._session.scalar(select(func.count()).select_from(Post).where(*condition))
        rows = self._session.scalars(
            select(Post)
            .where(*condition)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return [self._to_entity(row) for row in rows], int(total or 0)

    def _to_entity(self, row: Post) -> PostEntity:
        return PostEntity(
            id=row.id,
            board_id=row.board_id,
            author_id=row.author_id,
            title=row.title,
            content=row.content,
            created_at=row.created_at,
            updated_at=row.updated_at,
            deleted_at=row.deleted_at,
        )

    def _to_payload(self, post: PostEntity) -> dict:
        return {
            "id": post.id,
            "board_id": post.board_id,
            "author_id": post.author_id,
            "title": post.title,
            "content": post.content,
            "created_at": format_datetime(post.created_at),
            "updated_at": format_datetime(post.updated_at),
            "deleted_at": format_datetime(post.deleted_at) if post.deleted_at else None,
        }

    def _from_payload(self, payload: dict) -> PostEntity:
        return PostEntity(
            id=payload["id"],
            board_id=payload["board_id"],
            author_id=payload["author_id"],
            title=payload["title"],
            content=payload["content"],
            created_at=parse_datetime(payload["created_at"]),
            updated_at=parse_datetime(payload["updated_at"]),
            deleted_at=parse_datetime(payload["deleted_at"]) if payload["deleted_at"] else None,
        )

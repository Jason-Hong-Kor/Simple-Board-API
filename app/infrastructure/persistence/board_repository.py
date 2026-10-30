from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities.board import Board as BoardEntity
from app.domain.entities.board import BoardSort
from app.domain.errors import BoardNameAlreadyExists, NotFound
from app.infrastructure.cache.keys import board_cache_key, board_version_key, posts_version_key
from app.infrastructure.cache.redis_read_cache import RedisReadCache
from app.infrastructure.config import Settings
from app.infrastructure.persistence.datetimes import format_datetime, parse_datetime
from app.infrastructure.persistence.models import BOARD_ACTIVE_NAME_INDEX, Board

_ORDER_BY = {
    BoardSort.LATEST: (Board.created_at.desc(), Board.id.desc()),
    BoardSort.POST_COUNT: (Board.post_count.desc(), Board.id.desc()),
}


class SqlBoardRepository:
    def __init__(self, session: Session, cache: RedisReadCache, settings: Settings) -> None:
        self._session = session
        self._cache = cache
        self._settings = settings

    def add(self, board: BoardEntity) -> BoardEntity:
        row = Board(
            owner_id=board.owner_id,
            name=board.name,
            public=board.public,
            created_at=board.created_at,
            updated_at=board.updated_at,
            deleted_at=board.deleted_at,
        )
        self._session.add(row)
        self._commit()
        return self._to_entity(row)

    def get_by_id(self, board_id: int) -> BoardEntity | None:
        version = self._cache.get_int(board_version_key(board_id))
        cache_key = board_cache_key(board_id, version)
        cached = self._cache.get_json(cache_key)
        if cached is not None:
            return self._from_payload(cached)
        row = self._session.get(Board, board_id)
        if row is None:
            return None
        entity = self._to_entity(row)
        if entity.public and entity.deleted_at is None:
            self._cache.set_json(cache_key, self._to_payload(entity), self._settings.board_cache_ttl_seconds)
        return entity

    def update(self, board: BoardEntity) -> BoardEntity:
        row = self._session.get(Board, board.id)
        if row is None or board.id is None:
            raise NotFound()
        row.name = board.name
        row.public = board.public
        row.updated_at = board.updated_at
        row.deleted_at = board.deleted_at
        self._commit()
        entity = self._to_entity(row)
        if entity.id is not None:
            self._cache.increment(board_version_key(entity.id))
            if entity.deleted_at is not None or not entity.public:
                self._cache.increment(posts_version_key(entity.id))
        return entity

    def list_visible(
        self, viewer_id: int, sort: BoardSort, limit: int, offset: int
    ) -> tuple[list[BoardEntity], int]:
        condition = (Board.deleted_at.is_(None), or_(Board.public.is_(True), Board.owner_id == viewer_id))
        total = self._session.scalar(select(func.count()).select_from(Board).where(*condition))
        rows = self._session.scalars(
            select(Board)
            .where(*condition)
            .order_by(*_ORDER_BY[sort])
            .limit(limit)
            .offset(offset)
        ).all()
        return [self._to_entity(row) for row in rows], int(total or 0)

    def _commit(self) -> None:
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            if _violated_constraint(exc) == BOARD_ACTIVE_NAME_INDEX:
                raise BoardNameAlreadyExists() from None
            raise

    def _to_entity(self, row: Board) -> BoardEntity:
        return BoardEntity(
            id=row.id,
            owner_id=row.owner_id,
            name=row.name,
            public=row.public,
            created_at=row.created_at,
            updated_at=row.updated_at,
            deleted_at=row.deleted_at,
            post_count=row.post_count,
        )

    def _to_payload(self, board: BoardEntity) -> dict:
        return {
            "id": board.id,
            "owner_id": board.owner_id,
            "name": board.name,
            "public": board.public,
            "created_at": format_datetime(board.created_at),
            "updated_at": format_datetime(board.updated_at),
            "deleted_at": format_datetime(board.deleted_at) if board.deleted_at else None,
            "post_count": board.post_count,
        }

    def _from_payload(self, payload: dict) -> BoardEntity:
        return BoardEntity(
            id=payload["id"],
            owner_id=payload["owner_id"],
            name=payload["name"],
            public=payload["public"],
            created_at=parse_datetime(payload["created_at"]),
            updated_at=parse_datetime(payload["updated_at"]),
            deleted_at=parse_datetime(payload["deleted_at"]) if payload["deleted_at"] else None,
            post_count=payload.get("post_count", 0),
        )


def _violated_constraint(exc: IntegrityError) -> str | None:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)

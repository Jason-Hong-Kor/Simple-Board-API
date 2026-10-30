from datetime import datetime
from typing import Any

from pydantic import Field, StrictBool, field_serializer, field_validator

from app.application.page import Page
from app.domain.entities.board import Board, BoardSort
from app.interfaces.schemas.common import ApiSchema, PageQuery, reject_null, utc_iso

MIN_BOARD_NAME_LENGTH = 2
MAX_BOARD_NAME_LENGTH = 100


class CreateBoardRequest(ApiSchema):
    name: str = Field(min_length=MIN_BOARD_NAME_LENGTH, max_length=MAX_BOARD_NAME_LENGTH)
    public: StrictBool


class UpdateBoardRequest(ApiSchema):
    name: str | None = Field(default=None, min_length=MIN_BOARD_NAME_LENGTH, max_length=MAX_BOARD_NAME_LENGTH)
    public: StrictBool | None = None

    @field_validator("name", "public", mode="before")
    @classmethod
    def fields_not_null(cls, value: Any) -> Any:
        return reject_null(value)


class BoardListQuery(PageQuery):
    sort: BoardSort = BoardSort.LATEST


class BoardResponse(ApiSchema):
    id: int
    name: str = Field(min_length=MIN_BOARD_NAME_LENGTH, max_length=MAX_BOARD_NAME_LENGTH)
    public: bool
    owner_id: int
    post_count: int
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> str:
        return utc_iso(value)

    @classmethod
    def from_entity(cls, board: Board) -> "BoardResponse":
        return cls(
            id=board.id or 0,
            name=board.name,
            public=board.public,
            owner_id=board.owner_id,
            post_count=board.post_count,
            created_at=board.created_at,
            updated_at=board.updated_at,
        )


class BoardPageResponse(ApiSchema):
    items: list[BoardResponse]
    total: int
    limit: int
    offset: int

    @classmethod
    def from_page(cls, page: Page[Board]) -> "BoardPageResponse":
        return cls(
            items=[BoardResponse.from_entity(item) for item in page.items],
            total=page.total,
            limit=page.limit,
            offset=page.offset,
        )

from datetime import datetime
from typing import Any

from pydantic import Field, field_serializer, field_validator

from app.application.page import Page
from app.domain.entities.post import Post
from app.interfaces.schemas.common import ApiSchema, reject_null, utc_iso

MIN_TITLE_LENGTH = 2
MAX_TITLE_LENGTH = 100


class CreatePostRequest(ApiSchema):
    title: str = Field(min_length=MIN_TITLE_LENGTH, max_length=MAX_TITLE_LENGTH)
    content: str


class UpdatePostRequest(ApiSchema):
    title: str | None = Field(default=None, min_length=MIN_TITLE_LENGTH, max_length=MAX_TITLE_LENGTH)
    content: str | None = None

    @field_validator("title", "content", mode="before")
    @classmethod
    def fields_not_null(cls, value: Any) -> Any:
        return reject_null(value)


class PostResponse(ApiSchema):
    id: int
    board_id: int
    author_id: int
    title: str = Field(min_length=MIN_TITLE_LENGTH, max_length=MAX_TITLE_LENGTH)
    content: str
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_timestamps(self, value: datetime) -> str:
        return utc_iso(value)

    @classmethod
    def from_entity(cls, post: Post) -> "PostResponse":
        return cls(
            id=post.id or 0,
            board_id=post.board_id,
            author_id=post.author_id,
            title=post.title,
            content=post.content,
            created_at=post.created_at,
            updated_at=post.updated_at,
        )


class PostPageResponse(ApiSchema):
    items: list[PostResponse]
    total: int
    limit: int
    offset: int

    @classmethod
    def from_page(cls, page: Page[Post]) -> "PostPageResponse":
        return cls(
            items=[PostResponse.from_entity(item) for item in page.items],
            total=page.total,
            limit=page.limit,
            offset=page.offset,
        )

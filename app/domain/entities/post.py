from dataclasses import dataclass
from datetime import datetime


@dataclass
class Post:
    id: int | None
    board_id: int
    author_id: int
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None

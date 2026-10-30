from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class BoardSort(str, Enum):
    LATEST = "latest"
    POST_COUNT = "postCount"


@dataclass
class Board:
    id: int | None
    owner_id: int
    name: str
    public: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    post_count: int = 0

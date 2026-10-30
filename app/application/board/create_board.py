from datetime import datetime, timezone

from app.domain.entities.board import Board
from app.domain.ports.repositories import BoardRepository


class CreateBoard:
    def __init__(self, boards: BoardRepository) -> None:
        self._boards = boards

    def execute(self, owner_id: int, name: str, public: bool) -> Board:
        now = datetime.now(timezone.utc)
        board = Board(
            id=None,
            owner_id=owner_id,
            name=name,
            public=public,
            created_at=now,
            updated_at=now,
        )
        return self._boards.add(board)

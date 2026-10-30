from datetime import datetime, timezone

from app.application.board.access import owned_board
from app.domain.entities.board import Board
from app.domain.errors import EmptyUpdate
from app.domain.ports.repositories import BoardRepository


class UpdateBoard:
    def __init__(self, boards: BoardRepository) -> None:
        self._boards = boards

    def execute(
        self,
        board_id: int,
        actor_id: int,
        *,
        name: str | None,
        public: bool | None,
        update_name: bool,
        update_public: bool,
    ) -> Board:
        if not update_name and not update_public:
            raise EmptyUpdate()
        board = owned_board(self._boards, board_id, actor_id)
        if update_name and name is not None:
            board.name = name
        if update_public and public is not None:
            board.public = public
        board.updated_at = datetime.now(timezone.utc)
        return self._boards.update(board)

from datetime import datetime, timezone

from app.application.board.access import owned_board
from app.domain.ports.repositories import BoardRepository


class DeleteBoard:
    def __init__(self, boards: BoardRepository) -> None:
        self._boards = boards

    def execute(self, board_id: int, actor_id: int) -> None:
        board = owned_board(self._boards, board_id, actor_id)
        now = datetime.now(timezone.utc)
        board.deleted_at = now
        board.updated_at = now
        self._boards.update(board)

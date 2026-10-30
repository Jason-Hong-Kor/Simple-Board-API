from app.application.board.access import visible_board
from app.domain.entities.board import Board
from app.domain.ports.repositories import BoardRepository


class GetBoard:
    def __init__(self, boards: BoardRepository) -> None:
        self._boards = boards

    def execute(self, board_id: int, viewer_id: int) -> Board:
        return visible_board(self._boards, board_id, viewer_id)

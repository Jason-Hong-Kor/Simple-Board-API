from app.application.page import Page
from app.domain.entities.board import Board, BoardSort
from app.domain.ports.repositories import BoardRepository


class ListBoards:
    def __init__(self, boards: BoardRepository) -> None:
        self._boards = boards

    def execute(self, viewer_id: int, sort: BoardSort, limit: int, offset: int) -> Page[Board]:
        items, total = self._boards.list_visible(viewer_id, sort, limit, offset)
        return Page(items=items, total=total, limit=limit, offset=offset)

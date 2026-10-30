import pytest

from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.list_boards import ListBoards
from app.domain.entities.board import BoardSort
from tests.support.fakes import FakeBoardRepository

pytestmark = pytest.mark.unit


def test_list_boards_filters_visibility_and_pages() -> None:
    boards = FakeBoardRepository()
    CreateBoard(boards).execute(1, "첫번째", True)
    CreateBoard(boards).execute(1, "비공개", False)
    CreateBoard(boards).execute(2, "다른공개", True)
    deleted = CreateBoard(boards).execute(1, "삭제", True)
    DeleteBoard(boards).execute(deleted.id, 1)
    use_case = ListBoards(boards)

    other = use_case.execute(2, BoardSort.LATEST, limit=1, offset=0)
    owner = use_case.execute(1, BoardSort.LATEST, limit=10, offset=0)

    assert other.total == 2
    assert other.limit == 1
    assert other.offset == 0
    assert [item.name for item in other.items] == ["다른공개"]
    assert {item.name for item in owner.items} == {"첫번째", "비공개", "다른공개"}

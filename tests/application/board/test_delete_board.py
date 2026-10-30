import pytest

from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.get_board import GetBoard
from app.domain.errors import Forbidden, NotFound
from tests.support.fakes import FakeBoardRepository

pytestmark = pytest.mark.unit


def test_delete_board_is_soft_and_hidden() -> None:
    boards = FakeBoardRepository()
    board = CreateBoard(boards).execute(1, "공지", True)

    DeleteBoard(boards).execute(board.id, 1)

    saved = boards.get_by_id(board.id)
    assert saved is not None
    assert saved.deleted_at is not None
    with pytest.raises(NotFound):
        GetBoard(boards).execute(board.id, 1)
    with pytest.raises(NotFound):
        DeleteBoard(boards).execute(board.id, 1)


def test_non_owner_cannot_delete_board() -> None:
    boards = FakeBoardRepository()
    board = CreateBoard(boards).execute(1, "공지", True)

    with pytest.raises(Forbidden):
        DeleteBoard(boards).execute(board.id, 2)

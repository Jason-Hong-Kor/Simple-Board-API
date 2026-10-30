import pytest

from app.application.board.create_board import CreateBoard
from tests.support.fakes import FakeBoardRepository

pytestmark = pytest.mark.unit


def test_create_board_sets_owner() -> None:
    boards = FakeBoardRepository()

    board = CreateBoard(boards).execute(7, "공지", True)

    assert board.owner_id == 7
    assert board.public is True
    assert board.deleted_at is None

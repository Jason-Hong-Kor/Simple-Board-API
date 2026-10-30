import pytest

from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.get_board import GetBoard
from app.domain.errors import NotFound
from tests.support.fakes import FakeBoardRepository

pytestmark = pytest.mark.unit


def test_get_board_hides_private_and_deleted_boards() -> None:
    boards = FakeBoardRepository()
    public_board = CreateBoard(boards).execute(1, "공개", True)
    private_board = CreateBoard(boards).execute(1, "비공개", False)
    deleted = CreateBoard(boards).execute(1, "삭제", True)
    DeleteBoard(boards).execute(deleted.id, 1)
    use_case = GetBoard(boards)

    assert use_case.execute(public_board.id, 2).name == "공개"
    assert use_case.execute(private_board.id, 1).name == "비공개"
    with pytest.raises(NotFound):
        use_case.execute(private_board.id, 2)
    with pytest.raises(NotFound):
        use_case.execute(deleted.id, 1)
    with pytest.raises(NotFound):
        use_case.execute(999, 1)

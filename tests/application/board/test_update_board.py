import pytest

from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.update_board import UpdateBoard
from app.domain.errors import EmptyUpdate, Forbidden, NotFound
from tests.support.fakes import FakeBoardRepository

pytestmark = pytest.mark.unit


def test_owner_updates_provided_fields_only() -> None:
    boards = FakeBoardRepository()
    board = CreateBoard(boards).execute(1, "공지", True)

    updated = UpdateBoard(boards).execute(
        board.id, 1, name=None, public=False, update_name=False, update_public=True
    )

    assert updated.name == "공지"
    assert updated.public is False


def test_update_board_rejects_empty_change_non_owner_and_deleted_board() -> None:
    boards = FakeBoardRepository()
    board = CreateBoard(boards).execute(1, "공지", True)
    use_case = UpdateBoard(boards)

    with pytest.raises(EmptyUpdate):
        use_case.execute(board.id, 1, name=None, public=None, update_name=False, update_public=False)
    with pytest.raises(Forbidden):
        use_case.execute(board.id, 2, name="수정", public=None, update_name=True, update_public=False)
    DeleteBoard(boards).execute(board.id, 1)
    with pytest.raises(NotFound):
        use_case.execute(board.id, 1, name="수정", public=None, update_name=True, update_public=False)


def test_update_private_board_of_another_user_is_not_found() -> None:
    boards = FakeBoardRepository()
    board = CreateBoard(boards).execute(1, "비공개", False)

    with pytest.raises(NotFound):
        UpdateBoard(boards).execute(board.id, 2, name="수정", public=None, update_name=True, update_public=False)

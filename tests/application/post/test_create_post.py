import pytest

from app.application.board.create_board import CreateBoard
from app.application.post.create_post import CreatePost
from app.domain.errors import NotFound
from tests.support.fakes import FakeBoardRepository, FakePostRepository

pytestmark = pytest.mark.unit


def test_create_post_requires_a_visible_board() -> None:
    boards = FakeBoardRepository()
    posts = FakePostRepository()
    public_board = CreateBoard(boards).execute(1, "공개", True)
    private_board = CreateBoard(boards).execute(1, "비공개", False)
    use_case = CreatePost(boards, posts)

    created = use_case.execute(public_board.id, 2, "제목", "본문")

    assert created.board_id == public_board.id
    assert created.author_id == 2
    assert use_case.execute(private_board.id, 1, "제목", "본문").author_id == 1
    with pytest.raises(NotFound):
        use_case.execute(private_board.id, 2, "제목", "본문")
    with pytest.raises(NotFound):
        use_case.execute(999, 1, "제목", "본문")

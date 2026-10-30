import pytest

from app.application.board.create_board import CreateBoard
from app.application.board.update_board import UpdateBoard
from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.get_post import GetPost
from app.domain.errors import NotFound
from tests.support.fakes import FakeBoardRepository, FakePostRepository

pytestmark = pytest.mark.unit


def test_get_post_follows_board_visibility_and_soft_delete() -> None:
    boards = FakeBoardRepository()
    posts = FakePostRepository()
    board = CreateBoard(boards).execute(1, "공개", True)
    post = CreatePost(boards, posts).execute(board.id, 1, "제목", "본문")
    use_case = GetPost(boards, posts)

    assert use_case.execute(post.id, 2).title == "제목"
    UpdateBoard(boards).execute(board.id, 1, name=None, public=False, update_name=False, update_public=True)
    with pytest.raises(NotFound):
        use_case.execute(post.id, 2)
    assert use_case.execute(post.id, 1).title == "제목"
    DeletePost(boards, posts).execute(post.id, 1)
    with pytest.raises(NotFound):
        use_case.execute(post.id, 1)
    with pytest.raises(NotFound):
        use_case.execute(404, 1)

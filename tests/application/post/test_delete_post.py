import pytest

from app.application.board.create_board import CreateBoard
from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.get_post import GetPost
from app.domain.errors import Forbidden, NotFound
from tests.support.fakes import FakeBoardRepository, FakePostRepository

pytestmark = pytest.mark.unit


def test_delete_post_keeps_the_row_and_hides_it() -> None:
    boards = FakeBoardRepository()
    posts = FakePostRepository()
    board = CreateBoard(boards).execute(1, "공개", True)
    post = CreatePost(boards, posts).execute(board.id, 2, "제목", "본문")

    with pytest.raises(Forbidden):
        DeletePost(boards, posts).execute(post.id, 1)
    DeletePost(boards, posts).execute(post.id, 2)

    saved = posts.get_by_id(post.id)
    assert saved is not None
    assert saved.deleted_at is not None
    with pytest.raises(NotFound):
        GetPost(boards, posts).execute(post.id, 2)

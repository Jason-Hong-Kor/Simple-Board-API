import pytest

from app.application.board.create_board import CreateBoard
from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.update_post import UpdatePost
from app.domain.errors import EmptyUpdate, Forbidden, NotFound
from tests.support.fakes import FakeBoardRepository, FakePostRepository

pytestmark = pytest.mark.unit


def test_author_updates_post_and_others_are_rejected() -> None:
    boards = FakeBoardRepository()
    posts = FakePostRepository()
    board = CreateBoard(boards).execute(1, "공개", True)
    post = CreatePost(boards, posts).execute(board.id, 2, "제목", "본문")
    use_case = UpdatePost(boards, posts)

    updated = use_case.execute(post.id, 2, title="수정", content=None, update_title=True, update_content=False)

    assert updated.title == "수정"
    assert updated.content == "본문"
    with pytest.raises(Forbidden):
        use_case.execute(post.id, 1, title="가로채기", content=None, update_title=True, update_content=False)
    with pytest.raises(EmptyUpdate):
        use_case.execute(post.id, 2, title=None, content=None, update_title=False, update_content=False)
    DeletePost(boards, posts).execute(post.id, 2)
    with pytest.raises(NotFound):
        use_case.execute(post.id, 2, title="다시", content=None, update_title=True, update_content=False)

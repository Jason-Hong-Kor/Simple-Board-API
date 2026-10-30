import pytest

from app.application.board.create_board import CreateBoard
from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.list_posts import ListPosts
from app.domain.errors import NotFound
from tests.support.fakes import FakeBoardRepository, FakePostRepository

pytestmark = pytest.mark.unit


def test_list_posts_excludes_deleted_posts_and_hidden_boards() -> None:
    boards = FakeBoardRepository()
    posts = FakePostRepository()
    board = CreateBoard(boards).execute(1, "공개", True)
    private_board = CreateBoard(boards).execute(1, "비공개", False)
    CreatePost(boards, posts).execute(board.id, 1, "첫번째", "본문")
    deleted = CreatePost(boards, posts).execute(board.id, 1, "삭제", "본문")
    DeletePost(boards, posts).execute(deleted.id, 1)
    use_case = ListPosts(boards, posts)

    page = use_case.execute(board.id, None, limit=10, offset=0)

    assert page.total == 1
    assert [item.title for item in page.items] == ["첫번째"]
    assert page.limit == 10
    assert page.offset == 0
    with pytest.raises(NotFound):
        use_case.execute(private_board.id, None, limit=10, offset=0)
    assert use_case.execute(private_board.id, 1, limit=10, offset=0).total == 0

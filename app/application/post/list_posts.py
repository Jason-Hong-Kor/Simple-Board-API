from app.application.board.access import visible_board
from app.application.page import Page
from app.domain.entities.post import Post
from app.domain.ports.repositories import BoardRepository, PostRepository


class ListPosts:
    def __init__(self, boards: BoardRepository, posts: PostRepository) -> None:
        self._boards = boards
        self._posts = posts

    def execute(self, board_id: int, viewer_id: int, limit: int, offset: int) -> Page[Post]:
        visible_board(self._boards, board_id, viewer_id)
        items, total = self._posts.list_by_board(board_id, limit, offset)
        return Page(items=items, total=total, limit=limit, offset=offset)

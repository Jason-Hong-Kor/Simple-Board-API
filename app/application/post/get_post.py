from app.application.board.access import visible_board
from app.application.post.access import active_post
from app.domain.entities.post import Post
from app.domain.ports.repositories import BoardRepository, PostRepository


class GetPost:
    def __init__(self, boards: BoardRepository, posts: PostRepository) -> None:
        self._boards = boards
        self._posts = posts

    def execute(self, post_id: int, viewer_id: int) -> Post:
        post = active_post(self._posts, post_id)
        visible_board(self._boards, post.board_id, viewer_id)
        return post

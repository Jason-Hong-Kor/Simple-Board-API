from datetime import datetime, timezone

from app.application.board.access import visible_board
from app.application.post.access import active_post
from app.domain.errors import Forbidden
from app.domain.ports.repositories import BoardRepository, PostRepository


class DeletePost:
    def __init__(self, boards: BoardRepository, posts: PostRepository) -> None:
        self._boards = boards
        self._posts = posts

    def execute(self, post_id: int, actor_id: int) -> None:
        post = active_post(self._posts, post_id)
        visible_board(self._boards, post.board_id, actor_id)
        if post.author_id != actor_id:
            raise Forbidden()
        now = datetime.now(timezone.utc)
        post.deleted_at = now
        post.updated_at = now
        self._posts.update(post)

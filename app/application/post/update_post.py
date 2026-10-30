from datetime import datetime, timezone

from app.application.board.access import visible_board
from app.application.post.access import active_post
from app.domain.entities.post import Post
from app.domain.errors import EmptyUpdate, Forbidden
from app.domain.ports.repositories import BoardRepository, PostRepository


class UpdatePost:
    def __init__(self, boards: BoardRepository, posts: PostRepository) -> None:
        self._boards = boards
        self._posts = posts

    def execute(
        self,
        post_id: int,
        actor_id: int,
        *,
        title: str | None,
        content: str | None,
        update_title: bool,
        update_content: bool,
    ) -> Post:
        if not update_title and not update_content:
            raise EmptyUpdate()
        post = active_post(self._posts, post_id)
        visible_board(self._boards, post.board_id, actor_id)
        if post.author_id != actor_id:
            raise Forbidden()
        if update_title and title is not None:
            post.title = title
        if update_content and content is not None:
            post.content = content
        post.updated_at = datetime.now(timezone.utc)
        return self._posts.update(post)

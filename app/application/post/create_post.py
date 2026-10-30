from datetime import datetime, timezone

from app.application.board.access import visible_board
from app.domain.entities.post import Post
from app.domain.ports.repositories import BoardRepository, PostRepository


class CreatePost:
    def __init__(self, boards: BoardRepository, posts: PostRepository) -> None:
        self._boards = boards
        self._posts = posts

    def execute(self, board_id: int, author_id: int, title: str, content: str) -> Post:
        visible_board(self._boards, board_id, author_id)
        now = datetime.now(timezone.utc)
        post = Post(
            id=None,
            board_id=board_id,
            author_id=author_id,
            title=title,
            content=content,
            created_at=now,
            updated_at=now,
        )
        return self._posts.add(post)

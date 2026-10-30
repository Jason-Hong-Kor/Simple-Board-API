from app.domain.entities.post import Post
from app.domain.errors import NotFound
from app.domain.ports.repositories import PostRepository


def active_post(posts: PostRepository, post_id: int) -> Post:
    post = posts.get_by_id(post_id)
    if post is None or post.deleted_at is not None:
        raise NotFound()
    return post

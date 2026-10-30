from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.get_post import GetPost
from app.application.post.list_posts import ListPosts
from app.application.post.update_post import UpdatePost
from app.interfaces.api.deps import (
    get_create_post,
    get_delete_post,
    get_get_post,
    get_list_posts,
    get_required_user_id,
    get_update_post,
)
from app.interfaces.schemas.common import PageQuery
from app.interfaces.schemas.post import CreatePostRequest, PostPageResponse, PostResponse, UpdatePostRequest

router = APIRouter(tags=["posts"])


@router.post(
    "/boards/{boardId}/posts",
    status_code=status.HTTP_201_CREATED,
    operation_id="createPost",
    response_model=PostResponse,
)
def create_post(
    boardId: int,
    body: CreatePostRequest,
    actor_id: int = Depends(get_required_user_id),
    use_case: CreatePost = Depends(get_create_post),
) -> PostResponse:
    post = use_case.execute(boardId, actor_id, body.title, body.content)
    return PostResponse.from_entity(post)


@router.patch("/posts/{postId}", operation_id="updatePost", response_model=PostResponse)
def update_post(
    postId: int,
    body: UpdatePostRequest,
    actor_id: int = Depends(get_required_user_id),
    use_case: UpdatePost = Depends(get_update_post),
) -> PostResponse:
    post = use_case.execute(
        postId,
        actor_id,
        title=body.title,
        content=body.content,
        update_title="title" in body.model_fields_set,
        update_content="content" in body.model_fields_set,
    )
    return PostResponse.from_entity(post)


@router.delete("/posts/{postId}", status_code=status.HTTP_204_NO_CONTENT, operation_id="deletePost")
def delete_post(
    postId: int,
    actor_id: int = Depends(get_required_user_id),
    use_case: DeletePost = Depends(get_delete_post),
) -> Response:
    use_case.execute(postId, actor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/posts/{postId}", operation_id="getPost", response_model=PostResponse)
def get_post(
    postId: int,
    viewer_id: int = Depends(get_required_user_id),
    use_case: GetPost = Depends(get_get_post),
) -> PostResponse:
    post = use_case.execute(postId, viewer_id)
    return PostResponse.from_entity(post)


@router.get("/boards/{boardId}/posts", operation_id="listPosts", response_model=PostPageResponse)
def list_posts(
    boardId: int,
    query: Annotated[PageQuery, Query()],
    viewer_id: int = Depends(get_required_user_id),
    use_case: ListPosts = Depends(get_list_posts),
) -> PostPageResponse:
    page = use_case.execute(boardId, viewer_id, query.limit, query.offset)
    return PostPageResponse.from_page(page)

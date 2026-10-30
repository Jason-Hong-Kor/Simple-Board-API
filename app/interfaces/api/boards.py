from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.get_board import GetBoard
from app.application.board.list_boards import ListBoards
from app.application.board.update_board import UpdateBoard
from app.interfaces.api.deps import (
    get_create_board,
    get_delete_board,
    get_get_board,
    get_list_boards,
    get_required_user_id,
    get_update_board,
)
from app.interfaces.schemas.board import (
    BoardListQuery,
    BoardPageResponse,
    BoardResponse,
    CreateBoardRequest,
    UpdateBoardRequest,
)

router = APIRouter(prefix="/boards", tags=["boards"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="createBoard",
    response_model=BoardResponse,
)
def create_board(
    body: CreateBoardRequest,
    actor_id: int = Depends(get_required_user_id),
    use_case: CreateBoard = Depends(get_create_board),
) -> BoardResponse:
    board = use_case.execute(actor_id, body.name, body.public)
    return BoardResponse.from_entity(board)


@router.patch("/{boardId}", operation_id="updateBoard", response_model=BoardResponse)
def update_board(
    boardId: int,
    body: UpdateBoardRequest,
    actor_id: int = Depends(get_required_user_id),
    use_case: UpdateBoard = Depends(get_update_board),
) -> BoardResponse:
    board = use_case.execute(
        boardId,
        actor_id,
        name=body.name,
        public=body.public,
        update_name="name" in body.model_fields_set,
        update_public="public" in body.model_fields_set,
    )
    return BoardResponse.from_entity(board)


@router.delete("/{boardId}", status_code=status.HTTP_204_NO_CONTENT, operation_id="deleteBoard")
def delete_board(
    boardId: int,
    actor_id: int = Depends(get_required_user_id),
    use_case: DeleteBoard = Depends(get_delete_board),
) -> Response:
    use_case.execute(boardId, actor_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{boardId}", operation_id="getBoard", response_model=BoardResponse)
def get_board(
    boardId: int,
    viewer_id: int = Depends(get_required_user_id),
    use_case: GetBoard = Depends(get_get_board),
) -> BoardResponse:
    board = use_case.execute(boardId, viewer_id)
    return BoardResponse.from_entity(board)


@router.get("", operation_id="listBoards", response_model=BoardPageResponse)
def list_boards(
    query: Annotated[BoardListQuery, Query()],
    viewer_id: int = Depends(get_required_user_id),
    use_case: ListBoards = Depends(get_list_boards),
) -> BoardPageResponse:
    page = use_case.execute(viewer_id, query.sort, query.limit, query.offset)
    return BoardPageResponse.from_page(page)

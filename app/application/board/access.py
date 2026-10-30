from app.domain.entities.board import Board
from app.domain.errors import Forbidden, NotFound
from app.domain.ports.repositories import BoardRepository


def board_is_visible(board: Board, viewer_id: int) -> bool:
    if board.deleted_at is not None:
        return False
    if board.public:
        return True
    return viewer_id == board.owner_id


def visible_board(boards: BoardRepository, board_id: int, viewer_id: int) -> Board:
    board = boards.get_by_id(board_id)
    if board is None or not board_is_visible(board, viewer_id):
        raise NotFound()
    return board


def owned_board(boards: BoardRepository, board_id: int, actor_id: int) -> Board:
    board = visible_board(boards, board_id, actor_id)
    if board.owner_id != actor_id:
        raise Forbidden()
    return board

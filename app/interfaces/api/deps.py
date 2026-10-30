from collections.abc import Generator

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.application.auth.login import Login
from app.application.auth.logout import Logout
from app.application.auth.refresh_tokens import RefreshTokens
from app.application.board.create_board import CreateBoard
from app.application.board.delete_board import DeleteBoard
from app.application.board.get_board import GetBoard
from app.application.board.list_boards import ListBoards
from app.application.board.update_board import UpdateBoard
from app.application.post.create_post import CreatePost
from app.application.post.delete_post import DeletePost
from app.application.post.get_post import GetPost
from app.application.post.list_posts import ListPosts
from app.application.post.update_post import UpdatePost
from app.application.user.sign_up import SignUp
from app.domain.errors import Unauthenticated
from app.domain.ports.login_attempt_limiter import LoginAttemptLimiter
from app.domain.ports.token_issuer import ACCESS_TOKEN_TYPE, TokenIssuer
from app.domain.ports.token_revocation_store import TokenRevocationStore
from app.infrastructure.config import Settings
from app.infrastructure.persistence.board_repository import SqlBoardRepository
from app.infrastructure.persistence.post_repository import SqlPostRepository
from app.infrastructure.persistence.user_repository import SqlUserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_session(request: Request) -> Generator[Session, None, None]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings_from_state(request: Request) -> Settings:
    return request.app.state.settings


def get_token_issuer(request: Request) -> TokenIssuer:
    return request.app.state.token_issuer


def get_revocations(request: Request) -> TokenRevocationStore:
    return request.app.state.revocations


def get_login_attempts(request: Request) -> LoginAttemptLimiter:
    return request.app.state.login_attempts


def get_user_repository(session: Session = Depends(get_session)) -> SqlUserRepository:
    return SqlUserRepository(session)


def get_board_repository(
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings_from_state),
) -> SqlBoardRepository:
    return SqlBoardRepository(session, request.app.state.read_cache, settings)


def get_post_repository(
    request: Request,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings_from_state),
) -> SqlPostRepository:
    return SqlPostRepository(session, request.app.state.read_cache, settings)


def authenticate_access_token(
    token: str,
    token_issuer: TokenIssuer,
    revocations: TokenRevocationStore,
) -> int:
    claims = token_issuer.decode(token, verify_expiration=True)
    if claims.token_type != ACCESS_TOKEN_TYPE or revocations.is_revoked(claims.jti):
        raise Unauthenticated()
    return claims.user_id


def get_required_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token_issuer: TokenIssuer = Depends(get_token_issuer),
    revocations: TokenRevocationStore = Depends(get_revocations),
) -> int:
    if credentials is None:
        raise Unauthenticated()
    return authenticate_access_token(credentials.credentials, token_issuer, revocations)


def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    if credentials is None:
        raise Unauthenticated()
    return credentials.credentials


def get_sign_up(request: Request, users: SqlUserRepository = Depends(get_user_repository)) -> SignUp:
    return SignUp(users, request.app.state.password_hasher)


def get_login(
    request: Request,
    users: SqlUserRepository = Depends(get_user_repository),
    settings: Settings = Depends(get_settings_from_state),
) -> Login:
    return Login(
        users,
        request.app.state.password_hasher,
        request.app.state.token_issuer,
        settings.access_token_expires_in,
        settings.refresh_token_expires_in,
    )


def get_refresh_tokens(
    request: Request,
    settings: Settings = Depends(get_settings_from_state),
) -> RefreshTokens:
    return RefreshTokens(
        request.app.state.token_issuer,
        request.app.state.revocations,
        settings.access_token_expires_in,
        settings.refresh_token_expires_in,
    )


def get_logout(request: Request) -> Logout:
    return Logout(request.app.state.token_issuer, request.app.state.revocations)


def get_create_board(boards: SqlBoardRepository = Depends(get_board_repository)) -> CreateBoard:
    return CreateBoard(boards)


def get_update_board(boards: SqlBoardRepository = Depends(get_board_repository)) -> UpdateBoard:
    return UpdateBoard(boards)


def get_delete_board(boards: SqlBoardRepository = Depends(get_board_repository)) -> DeleteBoard:
    return DeleteBoard(boards)


def get_get_board(boards: SqlBoardRepository = Depends(get_board_repository)) -> GetBoard:
    return GetBoard(boards)


def get_list_boards(boards: SqlBoardRepository = Depends(get_board_repository)) -> ListBoards:
    return ListBoards(boards)


def get_create_post(
    boards: SqlBoardRepository = Depends(get_board_repository),
    posts: SqlPostRepository = Depends(get_post_repository),
) -> CreatePost:
    return CreatePost(boards, posts)


def get_update_post(
    boards: SqlBoardRepository = Depends(get_board_repository),
    posts: SqlPostRepository = Depends(get_post_repository),
) -> UpdatePost:
    return UpdatePost(boards, posts)


def get_delete_post(
    boards: SqlBoardRepository = Depends(get_board_repository),
    posts: SqlPostRepository = Depends(get_post_repository),
) -> DeletePost:
    return DeletePost(boards, posts)


def get_get_post(
    boards: SqlBoardRepository = Depends(get_board_repository),
    posts: SqlPostRepository = Depends(get_post_repository),
) -> GetPost:
    return GetPost(boards, posts)


def get_list_posts(
    boards: SqlBoardRepository = Depends(get_board_repository),
    posts: SqlPostRepository = Depends(get_post_repository),
) -> ListPosts:
    return ListPosts(boards, posts)

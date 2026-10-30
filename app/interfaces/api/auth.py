from fastapi import APIRouter, Depends, Request, Response, status

from app.application.auth.login import Login
from app.application.auth.logout import Logout
from app.application.auth.refresh_tokens import RefreshTokens
from app.domain.errors import InvalidCredentials
from app.domain.ports.login_attempt_limiter import LoginAttemptLimiter
from app.interfaces.api.deps import (
    get_bearer_token,
    get_login,
    get_login_attempts,
    get_logout,
    get_refresh_tokens,
)
from app.interfaces.schemas.auth import LoginRequest, LogoutRequest, RefreshTokenRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", operation_id="login", response_model=TokenResponse)
def login(
    request: Request,
    body: LoginRequest,
    use_case: Login = Depends(get_login),
    attempts: LoginAttemptLimiter = Depends(get_login_attempts),
) -> TokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    attempts.ensure_allowed(client_ip, body.email)
    try:
        pair = use_case.execute(body.email, body.password)
    except InvalidCredentials:
        attempts.record_failure(client_ip, body.email)
        raise
    attempts.reset(client_ip, body.email)
    return TokenResponse.from_pair(pair)


@router.post("/refresh", operation_id="refreshTokens", response_model=TokenResponse)
def refresh_tokens(
    body: RefreshTokenRequest,
    use_case: RefreshTokens = Depends(get_refresh_tokens),
) -> TokenResponse:
    pair = use_case.execute(body.refresh_token)
    return TokenResponse.from_pair(pair)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, operation_id="logout")
def logout(
    body: LogoutRequest,
    access_token: str = Depends(get_bearer_token),
    use_case: Logout = Depends(get_logout),
) -> Response:
    use_case.execute(access_token, body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.interfaces.api import auth, boards, posts, users
from app.interfaces.api.health import database_ready, redis_ready

router = APIRouter()
router.include_router(users.router)
router.include_router(auth.router)
router.include_router(boards.router)
router.include_router(posts.router)


@router.get("/health", operation_id="health", tags=["health"], response_model=None)
def health(request: Request) -> JSONResponse:
    ready = database_ready(request.app.state.engine) and redis_ready(request.app.state.redis)
    status_code = 200 if ready else 503
    body = {"status": "ok" if ready else "unavailable"}
    return JSONResponse(status_code=status_code, content=body)

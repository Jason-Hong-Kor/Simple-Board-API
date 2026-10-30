from fastapi import FastAPI
from redis import Redis

from app.infrastructure.cache.redis_read_cache import RedisReadCache
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.persistence.session import create_session_factory
from app.infrastructure.security.bcrypt_password_hasher import BcryptPasswordHasher
from app.infrastructure.security.jwt_token_issuer import JwtTokenIssuer
from app.infrastructure.security.redis_login_attempt_limiter import RedisLoginAttemptLimiter
from app.infrastructure.security.redis_token_revocation_store import RedisTokenRevocationStore
from app.interfaces.api.errors import register_exception_handlers
from app.interfaces.api.router import router


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    engine, session_factory = create_session_factory(app_settings.database_url)
    redis_client = Redis.from_url(
        app_settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    app = FastAPI(title="Simple Board API")
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.redis = redis_client
    app.state.read_cache = RedisReadCache(redis_client)
    app.state.password_hasher = BcryptPasswordHasher()
    app.state.token_issuer = JwtTokenIssuer(app_settings)
    app.state.revocations = RedisTokenRevocationStore(redis_client)
    app.state.login_attempts = RedisLoginAttemptLimiter(
        redis_client,
        limit=app_settings.login_attempt_limit,
        window_seconds=app_settings.login_attempt_window_seconds,
    )
    app.include_router(router)
    register_exception_handlers(app)
    return app


app = create_app()

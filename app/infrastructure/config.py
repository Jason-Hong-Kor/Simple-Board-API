from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SECONDS_PER_MINUTE = 60
# HS256 서명 키는 해시 출력 길이(32바이트) 이상이어야 한다.
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """값은 모두 환경 변수나 `.env`에서 읽는다. 코드에 기본값을 두지 않는다."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    redis_url: str
    jwt_secret: str = Field(min_length=MIN_JWT_SECRET_LENGTH)
    access_token_expire_minutes: int
    refresh_token_expire_minutes: int
    login_attempt_limit: int
    login_attempt_window_seconds: int
    board_cache_ttl_seconds: int
    post_cache_ttl_seconds: int
    post_list_cache_ttl_seconds: int

    @property
    def access_token_expires_in(self) -> int:
        return self.access_token_expire_minutes * SECONDS_PER_MINUTE

    @property
    def refresh_token_expires_in(self) -> int:
        return self.refresh_token_expire_minutes * SECONDS_PER_MINUTE


def get_settings() -> Settings:
    return Settings()

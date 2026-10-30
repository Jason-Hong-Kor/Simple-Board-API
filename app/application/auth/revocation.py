from datetime import datetime, timezone

from app.domain.ports.token_revocation_store import TokenRevocationStore


def revoke_until_expiry(store: TokenRevocationStore, jti: str, expires_at: datetime) -> None:
    remaining_seconds = int((expires_at - datetime.now(timezone.utc)).total_seconds())
    if remaining_seconds <= 0:
        return
    store.revoke(jti, remaining_seconds)


def consume_until_expiry(store: TokenRevocationStore, jti: str, expires_at: datetime) -> bool:
    remaining_seconds = int((expires_at - datetime.now(timezone.utc)).total_seconds())
    return store.try_revoke(jti, remaining_seconds)

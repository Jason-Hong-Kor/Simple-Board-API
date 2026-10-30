from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities.user import User as UserEntity
from app.domain.errors import EmailAlreadyExists
from app.infrastructure.persistence.models import User


class SqlUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: UserEntity) -> UserEntity:
        row = User(
            email=user.email,
            password_salt=user.password_salt,
            password_hash=user.password_hash,
            fullname=user.fullname,
            created_at=user.created_at,
        )
        self._session.add(row)
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            raise EmailAlreadyExists() from None
        return self._to_entity(row)

    def get_by_email(self, email: str) -> UserEntity | None:
        row = self._session.scalar(select(User).where(User.email == email))
        if row is None:
            return None
        return self._to_entity(row)

    def get_by_id(self, user_id: int) -> UserEntity | None:
        row = self._session.get(User, user_id)
        if row is None:
            return None
        return self._to_entity(row)

    def _to_entity(self, row: User) -> UserEntity:
        return UserEntity(
            id=row.id,
            email=row.email,
            password_salt=row.password_salt,
            password_hash=row.password_hash,
            fullname=row.fullname,
            created_at=row.created_at,
        )

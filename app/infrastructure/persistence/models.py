from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# 삭제된 게시판의 이름은 다시 쓸 수 있도록 삭제되지 않은 게시판끼리만 unique로 둔다.
BOARD_ACTIVE_NAME_INDEX = "uq_board_active_name"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    fullname: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Board(Base):
    __tablename__ = "board"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    public: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # 게시글 수 정렬을 목록 조회마다 집계하지 않도록 게시글 작성·삭제 트랜잭션에서 함께 갱신한다.
    post_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Post(Base):
    __tablename__ = "post"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    board_id: Mapped[int] = mapped_column(ForeignKey("board.id"), nullable=False, index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


Index(
    "ix_board_active_created_at",
    Board.created_at.desc(),
    postgresql_where=Board.deleted_at.is_(None),
)
Index(
    BOARD_ACTIVE_NAME_INDEX,
    Board.name,
    unique=True,
    postgresql_where=Board.deleted_at.is_(None),
)
Index(
    "ix_board_active_post_count",
    Board.post_count.desc(),
    Board.id.desc(),
    postgresql_where=Board.deleted_at.is_(None),
)
Index(
    "ix_post_board_active_created_at",
    Post.board_id,
    Post.created_at.desc(),
    postgresql_where=Post.deleted_at.is_(None),
)

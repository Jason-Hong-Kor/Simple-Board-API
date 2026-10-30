# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Simple Board API: a FastAPI + SQLAlchemy 2.0 (sync) + PostgreSQL 13 + Redis backend for users, boards, and posts. `miniproject.md` is the original assignment spec; `plan.md` is the design document that fixes every contract the spec leaves open (request/response shapes, auth, permissions, status codes, cache keys). Check `plan.md` before changing behavior — code is expected to match it. Docs, comments, log messages, and error details are in Korean; keep that convention.

## Commands (Windows / PowerShell, venv at `.venv`)

```powershell
docker compose up -d                                   # PostgreSQL (127.0.0.1:25000) + Redis (127.0.0.1:25100) only
docker compose --profile app up -d --build             # also run the API in a container (runs migrations on start)
.\.venv\Scripts\python -m pip install -r requirements-dev.lock
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --reload          # Swagger at http://127.0.0.1:8000/docs

.\.venv\Scripts\pytest -m unit                       # no services needed
.\.venv\Scripts\pytest -m integration                  # needs Compose PostgreSQL + Redis
.\.venv\Scripts\pytest tests/application/post/test_get_post.py::test_name   # single test
```

- `.env` (copied from `.env.example`) is the single source of config for both Compose and the app. `JWT_SECRET` must be ≥32 chars or the app refuses to start.
- `requirements*.lock` are generated with pip-tools (`pip-compile`) from `requirements*.txt`; the Dockerfile installs `requirements.lock`.
- Integration tests use database `<POSTGRES_DB>_test` (created and migrated automatically by `tests/conftest.py`) and Redis DB 1; each test truncates tables and flushes that Redis DB. Every test module must set `pytestmark = pytest.mark.unit` or `pytest.mark.integration` (exactly one); a `tests/conftest.py` collection hook aborts the run otherwise, and `--strict-markers` rejects unregistered marker names.

## Architecture

Clean Architecture, four layers under `app/`, dependency direction `interfaces → application → domain ← infrastructure`:

- **domain** — dataclass entities, ports (Protocols for repositories, token issuer, password hasher, revocation store, login limiter), and `DomainError` subclasses. Must not import fastapi/sqlalchemy/redis/pydantic; `tests/domain/test_boundaries.py` enforces this for both `domain` and `application`.
- **application** — one use case class per API operation (`CreatePost`, `RefreshTokens`, …) with an `execute()` method. Permission rules live here, shared via `application/board/access.py` (`visible_board`, `owned_board`) and `application/post/access.py`. Use cases raise domain errors, never HTTP codes.
- **infrastructure** — port implementations: SQLAlchemy models (separate from domain entities) and repositories, Redis read cache, JWT/bcrypt, Redis revocation store and login attempt limiter, `Settings` (pydantic-settings).
- **interfaces** — routers, Pydantic schemas (camelCase JSON), and `interfaces/api/deps.py`, which wires use cases from objects stored on `app.state`. `app/main.py:create_app()` is the composition root; tests call it with custom `Settings`.

Error mapping: `interfaces/api/errors.py` maps each `DomainError` subclass to a status code. DB connection errors (`OperationalError`/`InterfaceError`) become 503; other DB errors deliberately stay 500. Invisible resources (private board of another user, soft-deleted board/post) return 404, not 403, so existence isn't leaked.

Key cross-cutting behaviors (details in `plan.md`):
- **Every board/post endpoint requires an access token**, reads included (spec: public boards are visible to logged-in users).
- **Soft delete**: delete endpoints set `deleted_at`; posts of a deleted board stay in the DB but become invisible. Board names are unique only among non-deleted boards (partial unique index `uq_board_active_name`; `SqlBoardRepository` maps that violation to 409).
- **`board.post_count`** is a denormalized counter updated by `SqlPostRepository` inside the post create/soft-delete transaction (`post_count = post_count ± 1`); it backs `GET /boards?sort=postCount`. Post writes that change it also bump the board's cache version.
- **Caching** lives entirely inside the SQL repositories (use cases don't know about it). Cache-aside with **version-key invalidation**: writes `INCR` a version key (`infrastructure/cache/keys.py`) instead of deleting data keys, avoiding stale re-population races. Only single board/post reads and post lists are cached; board lists and private boards are not. Visibility checks always run in the use case even on cache hits. Redis failures in the read cache are logged and fall through to the DB.
- **Auth**: access + refresh JWTs (claims `sub`, `jti`, `exp`, `tokenType`). Refresh rotates both tokens and revokes the old refresh token atomically via `SET NX` on `auth:revoked:{jti}`; logout revokes both. Login failures are rate-limited per (client IP, email) pair; unknown emails still run a dummy bcrypt check to avoid timing leaks.

## Testing

Unit tests for use cases use in-memory fakes from `tests/support/fakes.py` (no DB/Redis). API/repository/scenario tests are integration tests using the `client`, `async_client`, or `db_session` fixtures from `tests/conftest.py`; shared API helpers are in `tests/support/api.py`.

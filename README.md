# Simple Board API

계정, 게시판, 게시글을 다루는 RESTful 백엔드 API입니다.

- 회원가입·로그인·로그아웃과 JWT 액세스/리프레시 토큰 기반 인증
- 공개·비공개 게시판과 게시글의 생성·수정·삭제·조회, 목록 페이지네이션
- 게시판 목록의 게시글 수 정렬
- Redis를 이용한 토큰 폐기, 로그인 시도 제한, 조회 캐시

코드는 Clean Architecture의 네 계층(`domain`, `application`, `infrastructure`, `interfaces`)으로 나뉘어 있습니다. 설계 결정과 세부 계약은 [plan.md](plan.md)에 정리되어 있습니다.

## 기술 스택

| 영역 | 사용 기술 |
| --- | --- |
| 언어 | Python 3.12 (로컬은 3.10 이상) |
| 웹 프레임워크 | FastAPI, Uvicorn |
| ORM / 마이그레이션 | SQLAlchemy 2.0 (psycopg 3), Alembic |
| DB | PostgreSQL 13 |
| 캐시·세션 | Redis 7.4 |
| 인증 | PyJWT (HS256), bcrypt |
| 설정 | pydantic-settings (`.env`) |
| 테스트 | pytest, pytest-asyncio, httpx |
| 실행 환경 | Docker Compose |

## 실행 준비

### 1. 가상환경

Python 3.10 이상이 필요합니다(컨테이너 이미지는 3.12). 프로젝트 루트에서 가상환경을 만들고, 버전이 고정된 lock 파일로 의존성을 설치합니다.

```powershell
python --version                                             # 3.10 이상인지 확인
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements-dev.lock
```

macOS·Linux에서는 `.\.venv\Scripts\python` 대신 `.venv/bin/python`을 씁니다.

- `requirements-dev.lock`에는 앱 의존성과 테스트 도구가 함께 들어 있습니다. 앱 실행에만 필요한 의존성은 `requirements.lock`에 있습니다.
- lock 파일은 `requirements*.txt`에서 pip-tools로 생성합니다. 의존성을 바꿀 때는 `.txt`를 고친 뒤 `pip-compile`로 lock 파일을 다시 만듭니다.
- **가상환경 폴더는 옮기지 마세요.** Windows에서 `alembic.exe`, `uvicorn.exe`, `pytest.exe` 같은 실행 파일에는 만들 때의 `python.exe` 절대 경로가 기록됩니다. 폴더를 옮기면 `Fatal error in launcher: Unable to create process using ...` 오류가 납니다. 이때는 가상환경을 지우고 다시 만듭니다.
  ```powershell
  Remove-Item -Recurse -Force .venv
  python -m venv .venv
  .\.venv\Scripts\python -m pip install -r requirements-dev.lock
  ```

### 2. 환경 변수

모든 설정은 프로젝트 루트의 `.env` 한 곳에서 읽습니다. Docker Compose와 앱이 같은 파일을 참조합니다.

```powershell
copy .env.example .env
```

복사한 뒤 `JWT_SECRET`을 32자 이상으로 채웁니다. 비어 있거나 짧으면 앱이 기동하지 않습니다.

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `developer`, `developer`, `devpassword` | DB 이름과 계정 |
| `POSTGRES_HOST`, `POSTGRES_PORT` | `127.0.0.1`, `25000` | DB 접속 주소 |
| `REDIS_HOST`, `REDIS_PORT` | `127.0.0.1`, `25100` | Redis 접속 주소 |
| `DATABASE_URL`, `REDIS_URL` | 위 값으로 조합 | 직접 고칠 필요 없음 |
| `JWT_SECRET` | 없음 (필수) | JWT 서명 키, 32자 이상 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `5` | 액세스 토큰 유효 시간 |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | `60` | 리프레시 토큰 유효 시간 |
| `LOGIN_ATTEMPT_LIMIT`, `LOGIN_ATTEMPT_WINDOW_SECONDS` | `10`, `900` | 같은 IP·이메일 조합의 로그인 실패 허용 횟수와 잠금 시간 |
| `BOARD_CACHE_TTL_SECONDS`, `POST_CACHE_TTL_SECONDS`, `POST_LIST_CACHE_TTL_SECONDS` | `600`, `300`, `60` | 조회 캐시 TTL |

접속 정보를 바꿀 때는 `POSTGRES_*`, `REDIS_*`만 고치면 됩니다.

### 3. 로컬에서 실행

1·2단계를 마친 뒤 실행합니다.

```powershell
docker compose up -d                                         # PostgreSQL, Redis만 기동
.\.venv\Scripts\alembic upgrade head                         # 마이그레이션 적용
.\.venv\Scripts\uvicorn app.main:app --reload
```

### 4. 확인

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json
- 헬스 체크: `GET /health`

Swagger의 **Authorize**에 로그인 응답의 `accessToken`을 넣으면 인증이 필요한 API를 호출할 수 있습니다.

## 테스트

테스트는 두 종류입니다.

- **유닛 테스트** (`unit` 마커): use case를 메모리 fake 리포지터리로 검증합니다. DB와 Redis가 필요 없습니다.
- **통합 테스트** (`integration` 마커): 실제 PostgreSQL과 Redis로 API, 리포지터리, 캐시를 검증합니다. 사용자 시나리오 테스트([tests/test_scenarios.py](tests/test_scenarios.py))도 여기에 포함됩니다.

모든 테스트 모듈은 상단에 `pytestmark = pytest.mark.unit` 또는 `pytestmark = pytest.mark.integration`을 지정해야 합니다. 마커가 없거나 둘 다 붙은 테스트가 있으면 [tests/conftest.py](tests/conftest.py)가 수집 단계에서 실행을 중단합니다. `--strict-markers`가 켜져 있어 등록되지 않은 마커 이름(오타)도 오류입니다.

```powershell
# 유닛 테스트
.\.venv\Scripts\pytest -m unit

# 통합 테스트 (docker compose up -d 필요)
.\.venv\Scripts\pytest -m integration

# 시나리오 테스트만
.\.venv\Scripts\pytest tests/test_scenarios.py

# 전체
.\.venv\Scripts\pytest
```

통합 테스트는 운영용 DB가 아니라 `<POSTGRES_DB>_test` 데이터베이스(기본 `developer_test`)와 Redis 1번 DB를 사용합니다. 테스트 DB는 처음 실행할 때 자동으로 만들어지고 마이그레이션되며, 테스트마다 테이블과 Redis를 비웁니다.

시나리오 테스트는 서버를 띄우지 않고 `httpx.AsyncClient`로 ASGI 앱을 직접 호출합니다. 다음 세 흐름을 처음부터 끝까지 검증합니다.

1. 공개·비공개 게시판이 사용자에 따라 다르게 보이고, 로그아웃한 토큰은 거부된다.
2. 소유자·작성자만 수정·삭제할 수 있고, 토큰 갱신과 로그아웃이 토큰을 폐기한다.
3. 잘못된 입력은 거절되고, 목록이 페이지 단위로 조회된다.

## API

`인증` 열이 ✓인 API는 `Authorization: Bearer <accessToken>` 헤더가 필요합니다. JSON 필드는 camelCase입니다.

| 메서드 | 경로 | operationId | 인증 | 설명 |
| --- | --- | --- | :---: | --- |
| POST | `/users` | `signUp` | | 회원가입 (`email`, `password`, `fullname`) |
| POST | `/auth/login` | `login` | | 로그인. 액세스·리프레시 토큰 발급 |
| POST | `/auth/refresh` | `refreshTokens` | | 리프레시 토큰으로 두 토큰 재발급 |
| POST | `/auth/logout` | `logout` | ✓ | 로그아웃. 액세스·리프레시 토큰 폐기 |
| POST | `/boards` | `createBoard` | ✓ | 게시판 생성 (`name`, `public`) |
| PATCH | `/boards/{boardId}` | `updateBoard` | ✓ | 게시판 이름·공개 여부 수정 (소유자만) |
| DELETE | `/boards/{boardId}` | `deleteBoard` | ✓ | 게시판 삭제 (소유자만) |
| GET | `/boards/{boardId}` | `getBoard` | ✓ | 게시판 단건 조회 |
| GET | `/boards` | `listBoards` | ✓ | 게시판 목록 (`limit`, `offset`, `sort=latest\|postCount`) |
| POST | `/boards/{boardId}/posts` | `createPost` | ✓ | 게시글 작성 (`title`, `content`) |
| PATCH | `/posts/{postId}` | `updatePost` | ✓ | 게시글 제목·본문 수정 (작성자만) |
| DELETE | `/posts/{postId}` | `deletePost` | ✓ | 게시글 삭제 (작성자만) |
| GET | `/posts/{postId}` | `getPost` | ✓ | 게시글 단건 조회 |
| GET | `/boards/{boardId}/posts` | `listPosts` | ✓ | 게시판의 게시글 목록 (`limit`, `offset`) |
| GET | `/health` | `health` | | DB·Redis 연결 확인 |

- 목록은 limit/offset 페이지네이션입니다. `limit`은 기본 20, 최대 100이고, 응답은 `{ items, total, limit, offset }`입니다.
- 게시판 목록의 기본 정렬은 최신 생성순입니다. `sort=postCount`면 삭제되지 않은 게시글 수가 많은 순입니다.
- 주요 상태 코드: 검증 실패 `422`, 인증 실패 `401`, 권한 없음 `403`, 대상 없음 `404`, 중복 `409`, 로그인 시도 초과 `429`, DB·Redis 장애 `503`.

# Simple Board API 작업 계획

## 목표

계정, 게시판, 게시글을 다루는 RESTful backend API를 만든다.

| 영역 | 스택 |
| --- | --- |
| 언어 | Python 3.12 |
| 프레임워크 | FastAPI |
| ORM | SQLAlchemy 2.0 |
| DB | PostgreSQL 13 |
| Cache | Redis |
| 마이그레이션 | Alembic |
| 테스트 | pytest + httpx |

OpenAPI `operationId`는 스펙과 동일한 이름을 사용한다. 토큰 갱신은 스펙에 없으므로 `refreshTokens`를 추가한다.

## 제공된 Compose 해석

제공된 `docker-compose.yml`은 들여쓰기와 키 위치가 깨져 있다. 값(이미지, DB 이름, 계정, 포트, Redis 저장 비활성화)은 유지하고 문법만 고친다.

수정해서 반영할 내용:

- `postgres: 13` → `postgres:13`
- `postgresq1` → `postgresql`
- `POSTGRES_USER` 앞의 불필요한 `-` 제거
- Redis의 `ports` / `volumes` 순서 오류 수정. Redis는 캐시이므로 볼륨을 두지 않는다
- 최상위 `volumes.postgres-data` 복구

접속 정보(DB 이름, 계정, 비밀번호, 포트)는 `.env`에만 정의하고, Compose와 앱 설정은 그 값을 참조한다. 값이 없으면 Compose가 기동을 거부한다(`${VAR:?…}`). 사용 중단된 `version` 키는 빼고, Redis 이미지는 `redis:7.4`로 고정한다.

```yaml
services:
  postgres:
    image: postgres:13
    environment:
      POSTGRES_DB: ${POSTGRES_DB:?POSTGRES_DB is required in .env}
      POSTGRES_USER: ${POSTGRES_USER:?POSTGRES_USER is required in .env}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required in .env}
    volumes:
      - postgres-data:/var/lib/postgresql/data
    ports:
      - "127.0.0.1:${POSTGRES_PORT:?POSTGRES_PORT is required in .env}:5432"
  redis:
    image: redis:7.4
    ports:
      - "127.0.0.1:${REDIS_PORT:?REDIS_PORT is required in .env}:6379"
    command: redis-server --save ""
  api:
    profiles: ["app"]
    build: .
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
      REDIS_URL: redis://redis:6379/0
volumes:
  postgres-data:
    driver: local
```

실제 파일에는 PostgreSQL·Redis healthcheck와 `api`의 `depends_on`이 더 있다.

로컬 기본 접속 정보(`.env.example`):

- PostgreSQL: `127.0.0.1:25000`, DB·계정 `developer`, 비밀번호 `devpassword`
- Redis: `127.0.0.1:25100`, DB `0`

## 스펙에 없는 계약 (구현 가정)

요청/응답 본문, 인증 방식, 권한, 목록 페이징은 스펙에 없다. 아래를 기본 계약으로 고정하고 구현한다.

### 공통

- JSON 필드는 camelCase (`createdAt`, `boardId`, `accessToken`).
- 경로 파라미터 이름은 스펙 그대로 `boardId`, `postId`.
- 시각은 UTC ISO 8601.
- 식별자는 PostgreSQL `bigint` 자동 증가.
- 게시판·게시글 삭제 API는 soft delete 후 `204`이며 본문이 없다. 행은 남기고 `deleted_at`만 기록한다.
- 오류 본문은 FastAPI 기본 형식 `{"detail": "..."}` 를 유지한다.
- 검증 실패 `422`, 인증 없음/토큰 무효 `401`, 소유자·작성자 아님 `403`, 대상 없음 `404`, 이메일·게시판 이름 중복 `409`, 로그인 시도 초과 `429`.
- PostgreSQL 연결 실패(`OperationalError`, `InterfaceError`)와 토큰 폐기 목록용 Redis 장애는 `503`이다. 제약 위반 같은 다른 DB 오류는 버그로 보고 `500`으로 둔다.
- 요청 필드에 `null`을 보내면 `422`다. 부분 수정에서 바꾸지 않을 필드는 아예 보내지 않는다.
- 비공개 게시판과 삭제된 게시판·게시글은 열람 권한이 없으면 `404`로 응답한다. 존재 여부를 구분하지 않는다.

### 인증

Redis가 있으므로 로그아웃과 갱신으로 토큰을 무효화할 수 있는 구조를 쓴다.

- 비밀번호는 사용자별 salt와 bcrypt를 결합해 저장한다. 해시만 저장하지 않는다.
- 로그인은 `accessToken`과 `refreshToken`을 함께 발급한다.
- `accessToken` 유효 시간은 5분, `refreshToken` 유효 시간은 1시간이다. 값은 환경 변수로 둔다.
- 클레임은 `sub`(user id), `jti`, `exp`, `tokenType`(`access` 또는 `refresh`)이다.
- 보호 API는 만료되지 않고 폐기되지 않은 `accessToken`만 받는다. `refreshToken`으로 보호 API를 호출하면 `401`이다.
- `accessToken`이 만료되고 `refreshToken`이 유효하면 두 토큰을 모두 새로 발급한다. 제시된 `refreshToken`은 그 시점에 폐기한다.
- `refreshToken`이 만료되었거나 폐기되었으면 재발급하지 않고 `401`이다.
- 로그아웃은 두 토큰의 `jti`를 남은 만료 시간만큼 Redis에 저장한다. 이후 같은 토큰은 `401`이다.
- `JWT_SECRET`은 32자 이상이어야 하며 코드와 Compose에 기본값을 두지 않는다. 없거나 짧으면 앱이 기동하지 않는다.
- 로그인 실패는 클라이언트 IP와 이메일을 묶어 센다. 같은 조합으로 `LOGIN_ATTEMPT_LIMIT`(10)회 실패하면 `LOGIN_ATTEMPT_WINDOW_SECONDS`(15분) 동안 `429`다. IP 단독, 이메일 단독 카운터는 두지 않는다. 다른 IP의 실패가 계정 주인을 잠그지 못하게 하기 위해서다. 로그인에 성공하면 그 조합의 카운터를 지운다. Redis 장애 시에는 제한 없이 통과시킨다.
- 이메일이 없는 계정으로 로그인해도 미리 만든 가짜 salt로 bcrypt 계산을 한 번 수행한다. 응답 시간으로 계정 존재 여부가 드러나지 않게 하기 위해서다.

### 권한

| 동작 | 인증 | 추가 조건 |
| --- | --- | --- |
| 회원가입, 로그인, 토큰 갱신 | 불필요 | 갱신은 유효한 `refreshToken` |
| 로그아웃 | 필요 | `accessToken`과 `refreshToken` |
| 게시판 목록 | 필요 | 삭제되지 않은 공개 게시판과 자신이 소유한 비공개 게시판 |
| 게시판 단건 조회 | 필요 | 삭제되지 않았고, 공개이거나 소유자일 것. 그 외는 `404` |
| 게시판 생성 | 필요 | 생성자가 소유자 |
| 게시판 수정/삭제 | 필요 | 소유자만. 이미 삭제된 게시판은 `404`. 삭제는 soft delete |
| 게시글 목록/단건 조회 | 필요 | 게시글과 소속 게시판이 삭제되지 않았고, 그 게시판을 열람할 수 있을 것 |
| 게시글 작성 | 필요 | 열람 가능한 게시판 |
| 게시글 수정/삭제 | 필요 | 작성자이고 소속 게시판을 열람할 수 있을 것. 삭제는 soft delete |

게시판을 삭제해도 소속 게시글 행은 지우지 않는다. 삭제된 게시판은 소유자를 포함해 누구도 열람할 수 없으므로, 그 게시글도 목록과 단건 조회에서 나오지 않는다. 복구 API는 없다.

### 요청과 응답

`POST /users` `signUp` → `201`

```json
{ "email": "user@example.com", "password": "password12", "fullname": "홍길동" }
```

```json
{ "id": 1, "email": "user@example.com", "fullname": "홍길동", "createdAt": "2026-10-29T00:00:00Z" }
```

비밀번호는 응답에 포함하지 않는다.

| 필드 | 규칙 |
| --- | --- |
| `email` | 255자 이하. `로컬@도메인.TLD` 형식이며 로컬 부분은 영문·숫자·`._%+-`, 도메인 라벨은 영문·숫자·`-`(앞뒤 `-` 불가), TLD는 영문 2~63자. 저장 전 소문자로 정규화하고 unique |
| `password` | 8~20자, 그리고 UTF-8 기준 72바이트 이하. bcrypt가 72바이트를 넘는 입력을 거부하므로 멀티바이트 문자로 글자 수 상한 안에서 72바이트를 넘으면 `422` |
| `fullname` | 2~20자. DB의 `user.fullname` 컬럼에 저장한다 |

`POST /auth/login` `login` → `200`

```json
{ "email": "user@example.com", "password": "password12" }
```

```json
{
  "accessToken": "<jwt>",
  "refreshToken": "<jwt>",
  "tokenType": "bearer",
  "accessTokenExpiresIn": 300,
  "refreshTokenExpiresIn": 3600
}
```

자격 증명이 틀리면 `401`. 존재 여부를 구분하지 않는다. `email`은 가입과 같은 형식 검사를 하고, `password`는 1~20자이면서 72바이트 이하다(가입 규칙보다 짧은 비밀번호도 `422`가 아니라 `401`로 끝나게 하기 위해서다). 시도 제한을 넘으면 `429`.

`POST /auth/refresh` `refreshTokens` → `200`

스펙의 13개 API 밖에 있다. `accessToken` 만료 후 재발급에 사용한다.

```json
{ "refreshToken": "<jwt>" }
```

`refreshToken`의 서명이 유효하고, 만료 전이며, 폐기 목록에 없고, `tokenType`이 `refresh`일 때 새 쌍을 발급한다. 응답 본문은 로그인과 같다. 요청에 실린 `refreshToken`은 응답 전에 폐기한다.

`POST /auth/logout` `logout` → `204`

`Authorization: Bearer <accessToken>`과 본문의 `refreshToken`을 함께 받는다.

```json
{ "refreshToken": "<jwt>" }
```

두 `jti`를 폐기한다. `accessToken`이 방금 만료되었더라도 서명이 맞고 `refreshToken`과 같은 사용자이면 로그아웃은 성공한다. 남은 수명이 없는 토큰은 폐기 목록에 넣지 않는다.

`POST /boards` `createBoard` → `201`

```json
{ "name": "공지", "public": true }
```

```json
{
  "id": 1,
  "name": "공지",
  "public": true,
  "ownerId": 1,
  "postCount": 0,
  "createdAt": "2026-10-29T00:00:00Z",
  "updatedAt": "2026-10-29T00:00:00Z"
}
```

`name`은 2~100자 필수이며 삭제되지 않은 게시판 사이에서 unique다. 중복이면 `409`, 삭제된 게시판의 이름은 다시 쓸 수 있다. `public`은 필수 boolean이며 `"true"`, `1` 같은 문자열·숫자는 받지 않는다(strict). `description`은 받지 않는다.

`PATCH /boards/{boardId}` `updateBoard` → `200`

`name`, `public` 중 전달된 필드만 변경. 최소 하나. 이름 중복은 `409`. 응답은 게시판 단건과 같다.

`DELETE /boards/{boardId}` `deleteBoard` → `204`

`deleted_at`에 현재 시각을 기록한다. 이미 삭제된 게시판은 `404`.

`GET /boards/{boardId}` `getBoard` → `200`

열람 가능한 게시판 단건. 비공개 게시판은 `ownerId`와 같은 사용자만 조회할 수 있다.

`GET /boards` `listBoards` → `200`

쿼리: `limit`(기본 20, 최대 100), `offset`(기본 0), `sort`(`latest` 기본 최신 생성순, `postCount` 삭제되지 않은 게시글 수 많은 순). 삭제되지 않은 게시판만.

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

`POST /boards/{boardId}/posts` `createPost` → `201`

```json
{ "title": "제목", "content": "본문" }
```

```json
{
  "id": 1,
  "boardId": 1,
  "authorId": 1,
  "title": "제목",
  "content": "본문",
  "createdAt": "2026-10-29T00:00:00Z",
  "updatedAt": "2026-10-29T00:00:00Z"
}
```

열람할 수 없는 게시판은 `404`. `title`은 2~100자 필수. `content`는 필수 문자열이며 길이 제한이 없다(빈 문자열 허용).

`PATCH /posts/{postId}` `updatePost` → `200`

`title`, `content` 부분 수정. 최소 하나. 길이 규칙은 작성과 같다. 응답은 게시글 단건.

`DELETE /posts/{postId}` `deletePost` → `204`

`deleted_at`에 현재 시각을 기록한다. 이미 삭제된 게시글은 `404`.

`GET /posts/{postId}` `getPost` → `200`

삭제되지 않은 게시글. 소속 게시판이 삭제되었거나 열람할 수 없으면 `404`.

`GET /boards/{boardId}/posts` `listPosts` → `200`

열람할 수 없는 게시판은 `404`. 삭제되지 않은 게시글만 반환한다. 쿼리와 목록 봉투는 게시판 목록과 같다. 최신 생성순.

## 아키텍처

Clean Architecture의 의존성 규칙을 따르는 4개 계층으로 나눈다. 바깥 계층이 안쪽 계층을 호출하고, 안쪽 계층은 바깥 계층을 import하지 않는다.

```text
interfaces → application → domain ← infrastructure
```

| 계층 | 역할 | 두지 않는 것 |
| --- | --- | --- |
| domain | 엔티티, 리포지터리·토큰·비밀번호 포트, 도메인 오류 | FastAPI, SQLAlchemy, Redis, Pydantic |
| application | operation 하나당 use case 하나. 권한, soft delete, 토큰 갱신 규칙 | HTTP 상태 코드, ORM 세션 |
| infrastructure | 포트 구현. SQLAlchemy 모델, Redis 폐기 목록, 조회 캐시, bcrypt, JWT | 업무 규칙의 분기 |
| interfaces | 라우터, 요청·응답 스키마, 의존성 조립 | 쿼리와 해시 계산 |

`app/main.py`가 구성 루트다. infrastructure 구현을 application 포트에 주입한다.

도메인 엔티티와 SQLAlchemy 모델은 별개다. 테이블 매핑은 infrastructure에만 둔다.

## 코드 스타일

Clean Code를 구현 기준으로 둔다.

- 이름만으로 역할이 드러나게 한다. `data`, `handle`, `process`처럼 범위가 보이지 않는 이름은 쓰지 않는다.
- 함수와 use case는 한 가지 변경 이유만 가진다. 갱신 use case는 검증, 폐기, 재발급을 각각 이름 있는 함수로 나눈다.
- 중첩 분기를 줄이고, 실패는 계층에 맞는 예외로 일찍 반환한다.
- 5분, 1시간, 목록 기본 크기 같은 값은 이름 있는 상수로 둔다.
- 주석으로 동작을 반복 설명하지 않는다. 만료 정책처럼 코드만으로 안 보이는 이유만 적는다.
- 계층을 건너뛰지 않는다. 라우터가 ORM을 호출하지 않고, use case가 `Request`를 받지 않는다.

## API 문서

FastAPI가 만드는 OpenAPI를 켜 두고, Swagger UI에서 명세 확인과 호출을 한다.

- Swagger UI는 `GET /docs`, 스펙 JSON은 `GET /openapi.json`이다.
- 라우트마다 `operation_id`, `tags`, 성공 상태 코드, 응답 모델을 지정한다. `operation_id`는 이 계획의 이름과 같다.
- 태그는 `users`, `auth`, `boards`, `posts`다.
- HTTP Bearer 보안 스키마를 등록한다. Swagger의 Authorize에 `accessToken`을 넣으면 보호 API를 호출할 수 있다.
- 요청·응답 필드는 이 계획의 JSON과 같게 스키마에 나온다.

## 디렉터리

```text
plan.md
docker-compose.yml
Dockerfile
requirements.txt
.env.example
alembic.ini
alembic/
app/
  main.py
  domain/
    entities/
      user.py
      board.py
      post.py
    ports/
      repositories.py
      password_hasher.py
      token_issuer.py
      token_revocation_store.py
    errors.py
  application/
    user/
      create_user.py
    auth/
      login.py
      logout.py
      refresh_tokens.py
    board/
      create_board.py
      update_board.py
      delete_board.py
      get_board.py
      list_boards.py
    post/
      create_post.py
      update_post.py
      delete_post.py
      get_post.py
      list_posts.py
  infrastructure/
    config.py
    persistence/
      models.py
      session.py
      user_repository.py
      board_repository.py
      post_repository.py
    cache/
      redis_read_cache.py
    security/
      bcrypt_password_hasher.py
      jwt_token_issuer.py
      redis_token_revocation_store.py
  interfaces/
    api/
      router.py
      users.py
      auth.py
      boards.py
      posts.py
      deps.py
    schemas/
      user.py
      auth.py
      board.py
      post.py
tests/
  conftest.py
  support/
    fakes.py
  application/
    user/
      test_create_user.py
    auth/
      test_login.py
      test_logout.py
      test_refresh_tokens.py
    board/
      test_create_board.py
      test_update_board.py
      test_delete_board.py
      test_get_board.py
      test_list_boards.py
    post/
      test_create_post.py
      test_update_post.py
      test_delete_post.py
      test_get_post.py
      test_list_posts.py
  infrastructure/
    security/
      test_bcrypt_password_hasher.py
      test_jwt_token_issuer.py
    cache/
      test_redis_read_cache.py
    persistence/
      test_board_repository.py
      test_post_repository.py
  interfaces/
    api/
      test_users.py
      test_auth.py
      test_boards.py
      test_posts.py
```

테스트 파일은 대응하는 `app/` 하위 경로를 그대로 따른다. 테스트가 필요 없는 모듈은 파일을 만들지 않는다. `tests/conftest.py`와 `tests/support/`는 pytest 공통 장치라 업무 모듈 경로에 넣지 않는다.

기능 단위 테스트는 해당 use case만 만든다. 리포지터리, 비밀번호 해시, 토큰 발급, 폐기 목록은 `tests/support/fakes.py`의 대역으로 바꾸고 PostgreSQL과 Redis를 쓰지 않는다. bcrypt와 JWT처럼 프로세스 안에서 끝나는 infrastructure도 단위 테스트한다.

PostgreSQL이나 Redis가 필요한 저장소, 캐시, HTTP 흐름은 같은 경로에 두되 pytest marker `integration`을 붙인다. 이 테스트만 Compose의 PostgreSQL, Redis와 `developer_test` 데이터베이스를 쓴다.

## 데이터 모델

테이블명과 SQLAlchemy 모델 클래스명은 단수다. `user`, `board`, `post`.

### `user`

| 컬럼 | 타입 | 제약 |
| --- | --- | --- |
| id | bigint | PK |
| email | varchar(255) | unique, not null |
| password_salt | varchar(64) | not null |
| password_hash | varchar(128) | not null |
| fullname | varchar(100) | not null |
| created_at | timestamptz | not null |

비밀번호 저장:

1. 가입마다 `bcrypt.gensalt(rounds=12)`로 salt를 새로 만든다. 이 값에는 알고리즘 식별자, cost, 16바이트 salt가 들어 있다.
2. salt 문자열을 `password_salt`에 저장한다.
3. `bcrypt.hashpw(password, password_salt)` 결과를 `password_hash`에 저장한다.
4. 로그인 검증은 저장된 `password_salt`로 같은 계산을 다시 하고, `password_hash`와 상수 시간으로 비교한다. 해시에 포함된 salt가 아니라 `password_salt` 컬럼을 입력으로 쓴다.
5. 응답과 로그에 salt, hash, 평문 비밀번호를 넣지 않는다.

같은 비밀번호라도 사용자마다 salt가 다르므로 hash도 다르다.

### `board`

| 컬럼 | 타입 | 제약 |
| --- | --- | --- |
| id | bigint | PK |
| owner_id | bigint | FK `user.id`, not null |
| name | varchar(100) | not null |
| public | boolean | not null |
| post_count | integer | not null, default 0 |
| created_at | timestamptz | not null |
| updated_at | timestamptz | not null |
| deleted_at | timestamptz | null |

`description` 컬럼은 두지 않는다. PostgreSQL에 `tinyint`가 없으므로 공개 여부는 `boolean`으로 저장한다. `true`는 공개, `false`는 비공개이며 비공개 게시판은 `owner_id` 사용자만 열람할 수 있다.

삭제는 `deleted_at`을 채우는 soft delete다. 조회 조건은 `deleted_at is null`이다.

`name`은 부분 unique 인덱스 `uq_board_active_name (name) WHERE deleted_at IS NULL`로 보장한다. 애플리케이션에서 먼저 조회하는 방식은 동시 생성 경쟁을 막지 못하므로 DB 제약 위반을 `409`로 바꾼다.

`post_count`는 삭제되지 않은 게시글 수다. 게시글 수 정렬을 요청마다 `COUNT ... GROUP BY`로 계산하면 게시글 전체를 읽어야 하므로, 게시글 작성·삭제 트랜잭션 안에서 `post_count = post_count ± 1` 한 문장으로 갱신한다. 정렬은 `ix_board_active_post_count (post_count DESC, id DESC) WHERE deleted_at IS NULL`을 쓴다.

### `post`

| 컬럼 | 타입 | 제약 |
| --- | --- | --- |
| id | bigint | PK |
| board_id | bigint | FK `board.id`, not null, index |
| author_id | bigint | FK `user.id`, not null |
| title | varchar(200) | not null |
| content | text | not null |
| created_at | timestamptz | not null |
| updated_at | timestamptz | not null |
| deleted_at | timestamptz | null |

삭제는 `deleted_at`을 채우는 soft delete다. 게시판 삭제와 데이터베이스 cascade로 잇지 않는다. 사용자를 삭제하는 API는 없다.

## Redis

Redis는 세 용도로 쓴다. 토큰 폐기 목록, 로그인 시도 카운터, 게시판·게시글 조회 캐시다. 캐시는 infrastructure의 리포지터리가 담당하고, use case는 키를 알지 못한다. 열람 가능 여부는 캐시가 아니라 use case가 판단한다.

### 토큰 폐기

키: `auth:revoked:{jti}`

`accessToken`과 `refreshToken` 모두 같은 형식을 쓴다. 값은 `1`, TTL은 해당 JWT `exp`까지 남은 초다. 갱신에 성공하면 이전 `refreshToken`의 `jti`를 즉시 이 키로 폐기한다.

갱신은 `SET auth:revoked:{jti} 1 NX EX {ttl}` 한 번으로 폐기 여부 확인과 폐기를 동시에 한다. 같은 `refreshToken`으로 동시에 갱신해도 하나만 성공한다.

### 로그인 시도 카운터

키: `auth:login:{clientIp}:{email}` (이메일은 소문자)

실패하면 Lua 스크립트 하나로 `INCR`과 첫 증가 시 `EXPIRE {LOGIN_ATTEMPT_WINDOW_SECONDS}`를 함께 실행한다. 두 명령 사이에서 실패해 TTL 없는 카운터가 남는 일을 막기 위해서다. 로그인에 성공하면 키를 지운다.

### 조회 캐시

조회 캐시는 cache-aside만 사용한다. 애플리케이션이 캐시를 직접 읽고, 없을 때만 DB를 조회해 채운다. DB나 Redis가 캐시를 갱신하지 않는다.

조회:

1. 캐시 키를 읽는다.
2. 값이 있으면 DB를 조회하지 않고 그 값을 쓴다.
3. 값이 없으면 DB를 조회한다.
4. 캐시 대상이면 TTL과 함께 저장한 뒤 반환한다.

쓰기:

1. DB에 먼저 반영한다.
2. 반영이 성공하면 해당 version을 올린다.
3. 쓴 값을 캐시에 다시 넣지 않는다. 다음 조회가 없을 때 DB 값으로 채운다.

단건 캐시도 키를 지우지 않고 version으로 무효화한다. 키를 지우는 방식은, 쓰기 직전에 DB를 읽은 조회 요청이 쓰기가 끝난 뒤 옛 값을 같은 키에 다시 저장하는 경쟁을 막지 못한다. version을 올리면 늦게 저장된 옛 값은 이전 version 키에 남아 다시 읽히지 않는다.

Redis 장애 시 캐시는 건너뛰고 DB로 조회한다. 조회·저장·무효화 실패는 모두 경고 로그를 남긴다. 무효화(version 증가)가 실패하면 이전 값이 TTL까지 남을 수 있으므로 로그로 추적한다.

캐시하는 것은 단건 조회와 게시글 목록뿐이다. 생성·수정·삭제 응답, 비공개 게시판, 게시판 목록은 캐시하지 않는다. 게시판 목록은 열람 가능한 게시판만 한 쿼리로 가져온다. 공개 게시판과 본인 비공개 게시판을 포함한다.

| 키 | 값 | TTL |
| --- | --- | --- |
| `board:{boardId}:v{version}` | 공개이고 삭제되지 않은 게시판 | 10분 |
| `post:{postId}:v{version}` | 삭제되지 않은 게시글과 소속 `boardId` | 5분 |
| `board:{boardId}:posts:v{version}:{limit}:{offset}` | 해당 게시판의 글 목록 | 1분 |

| version 키 | 대상 |
| --- | --- |
| `board:{boardId}:version` | 게시판 단건 |
| `post:{postId}:version` | 게시글 단건 |
| `board:{boardId}:posts:version` | 게시판의 글 목록 |

`version`은 각 version 키 정수를 `INCR`한 값이다(없으면 0). 데이터 키에 넣어서 이전 값을 하나씩 지우지 않는다. version 키에는 TTL을 두지 않는다. 데이터 키는 모두 TTL이 있으므로 Redis 메모리 상한을 둘 때는 `volatile-ttl`로 데이터 키만 밀리게 한다.

무효화는 쓰기가 성공한 뒤에 한다. TTL은 무효화가 빠졌을 때의 상한이다.

- 게시판 수정, 삭제, `public` 변경: `board:{boardId}:version`을 올린다.
- 게시판 삭제 또는 비공개 전환: 위 작업에 더해 `board:{boardId}:posts:version`도 올린다.
- 게시글 작성: 소속 게시판의 `board:{boardId}:posts:version`과 `board:{boardId}:version`(`postCount` 변경)을 올린다.
- 게시글 수정, 삭제: `post:{postId}:version`과 소속 게시판의 `board:{boardId}:posts:version`을 올린다. 삭제면 `board:{boardId}:version`도 올린다.

게시글 단건은 캐시에 있어도, 반환 전에 소속 게시판의 공개 여부와 `deleted_at`을 확인한다. 게시판을 볼 수 없으면 `404`다. 글 목록 캐시도 게시판 열람 판단을 통과한 뒤에만 읽는다.

## 환경 변수

`.env`가 설정의 유일한 출처다. `.env.example`을 복사해 만들고 `JWT_SECRET`을 채운다. `app/infrastructure/config.py`에는 기본값을 두지 않으므로 값이 빠지면 앱이 기동하지 않는다. `alembic.ini`에도 접속 URL을 두지 않고 `alembic/env.py`가 `DATABASE_URL`을 읽는다.

```text
POSTGRES_DB=developer
POSTGRES_USER=developer
POSTGRES_PASSWORD=devpassword
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=25000
REDIS_HOST=127.0.0.1
REDIS_PORT=25100

DATABASE_URL=postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}
REDIS_URL=redis://${REDIS_HOST}:${REDIS_PORT}/0

JWT_SECRET=
ACCESS_TOKEN_EXPIRE_MINUTES=5
REFRESH_TOKEN_EXPIRE_MINUTES=60
LOGIN_ATTEMPT_LIMIT=10
LOGIN_ATTEMPT_WINDOW_SECONDS=900
BOARD_CACHE_TTL_SECONDS=600
POST_CACHE_TTL_SECONDS=300
POST_LIST_CACHE_TTL_SECONDS=60
```

`DATABASE_URL`, `REDIS_URL`은 같은 파일의 접속 정보를 `${VAR}`로 참조한다. pydantic-settings(python-dotenv)와 Docker Compose 모두 이 참조를 펼친다. 앱 컨테이너는 Compose가 `DATABASE_URL`, `REDIS_URL`을 `postgres`, `redis` 서비스 이름으로 덮어쓴다. 통합 테스트는 `DATABASE_URL`의 DB 이름 뒤에 `_test`를 붙인 DB와 Redis DB `1`을 쓴다.

## 구현 순서

1. Compose 정리, `requirements.txt`, 계층 디렉터리, 구성 루트, `GET /health`, Swagger UI.
2. 도메인 엔티티와 포트, SQLAlchemy 모델, Alembic 초기 마이그레이션, 리포지터리 구현.
3. salt와 bcrypt, access/refresh JWT, Redis 폐기 목록.
4. `signUp`, `login`, `refreshTokens`, `logout`.
5. 게시판 5개 use case와 라우터. 공개 여부, 소유자 검사, soft delete, 단건 캐시와 무효화.
6. 게시글 5개 use case와 라우터. 작성자 검사, 게시판 열람 가능 여부, soft delete, 단건·목록 캐시와 무효화.
7. 기능별 단위 테스트와 `integration` 테스트. 통합 테스트만 Compose의 PostgreSQL/Redis를 사용한다. 테스트 DB는 `developer`와 분리한 `developer_test`를 만들고 테스트 시작 시 스키마를 초기화한다.
8. 앱 기동 방법과 환경 변수를 `README.md`에 적는다. 이 파일은 구현 단계에서 추가한다.

## 테스트로 확인할 것

- 회원가입 후 `password_salt`와 `password_hash`가 모두 저장되고, 평문은 응답과 DB에 없다.
- 같은 비밀번호로 만든 두 계정의 salt와 hash가 서로 다르다.
- 저장된 salt로 계산한 값만 로그인에 성공한다.
- 같은 이메일 재가입은 `409`.
- 삭제되지 않은 게시판과 같은 이름으로 생성·수정하면 `409`. 삭제된 게시판의 이름은 다시 쓸 수 있다.
- `sort=postCount`는 삭제되지 않은 게시글 수 많은 순이고, 게시글 작성·삭제가 `postCount`에 반영된다.
- 로그인 성공 시 `accessToken`은 5분, `refreshToken`은 1시간 뒤 만료된다. 잘못된 비밀번호는 `401`.
- 유효한 `accessToken`만 보호 API에 통과한다. `refreshToken`을 Bearer로 쓰면 `401`.
- `refreshToken`이 유효하면 `accessToken`과 `refreshToken`이 둘 다 바뀌고, 이전 `refreshToken`은 `401`이다.
- 만료되었거나 폐기된 `refreshToken`으로 갱신하면 `401`이며 새 토큰이 없다.
- 로그아웃 후 두 토큰으로 보호 API와 갱신이 모두 `401`이다.
- 토큰 없이 게시판/게시글 생성 시 `401`.
- 조회 API를 포함한 게시판·게시글 API는 토큰 없이 호출하면 `401`이다.
- 비공개 게시판은 소유자만 단건 조회와 글 목록 조회가 되고, 다른 사용자는 `404`이며 목록에도 나오지 않는다.
- 소유자가 아닌 사용자의 게시판 수정/삭제는 `403`.
- 작성자가 아닌 사용자의 게시글 수정/삭제는 `403`.
- 없는 `boardId` / `postId`는 `404`.
- 게시판 삭제 후에도 `board` 행은 남고 `deleted_at`이 채워지며, 조회와 소속 게시글 조회는 `404`다.
- 게시글 삭제 후에도 `post` 행은 남고 `deleted_at`이 채워지며, 조회는 `404`다.
- 공개 게시판을 조회하면 `board:{boardId}:v{version}`이 생기고 TTL은 10분 이하다. 비공개 게시판 키는 생기지 않는다.
- 게시판 수정, 삭제, `public` 변경 후 `board:{boardId}:version`이 증가한다. 변경된 값을 캐시에 다시 쓰지 않는다.
- 게시글 수정, 삭제 후 `post:{postId}:version`과 `board:{boardId}:posts:version`이 증가하고, 작성 후에는 `board:{boardId}:posts:version`이 증가한다.
- 옛 게시글 값이 이전 version 키에 늦게 저장되어도, 삭제 후 조회는 삭제된 상태를 돌려준다.
- 게시판을 비공개로 바꾼 뒤 게시글 키가 남아 있어도 다른 사용자의 조회는 `404`다.
- 캐시 무효화가 실패하면 경고 로그가 남는다.
- UTF-8 72바이트를 넘는 비밀번호는 20자 이내여도 `422`다.
- `a+b@ex.com`, `user@ex.company` 같은 이메일로 가입할 수 있다.
- 같은 IP·이메일 조합으로 한도만큼 실패하면 `429`이고, 다른 IP의 실패는 영향을 주지 않으며, 로그인에 성공하면 카운터가 초기화된다.
- `JWT_SECRET`이 없거나 32자 미만이면 설정 로딩이 실패한다.
- DB 연결 실패는 `503`, 다른 DB 오류는 `500`이다.
- 게시판 목록은 Redis에 저장하지 않는다. 모든 사용자의 목록을 DB에서 조회한다.
- 목록의 `limit` / `offset` / `total`.
- 각 성공 상태 코드가 스펙과 같다. (`201`, `200`, `204`)

## 완료 기준

- 스펙의 13개 operation과 `refreshTokens`가 위 경로, 메서드, 상태 코드, operationId로 동작한다.
- `GET /docs`에서 위 operation의 요청·응답을 보고 Authorize와 Try it out으로 호출할 수 있다.
- 단위 테스트는 use case와 순수 infrastructure를 DB, Redis 없이 기능별로 통과한다.
- domain과 application이 FastAPI, SQLAlchemy, Redis를 import하지 않는다.
- `docker compose up -d` 후 마이그레이션과 uvicorn으로 API가 PostgreSQL, Redis에 연결된다.
- 위 테스트가 통과한다.

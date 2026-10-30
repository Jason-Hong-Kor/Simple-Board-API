"""서버를 띄우지 않고 사용자 시나리오로 API를 호출한다.

`async_client`는 httpx.AsyncClient와 ASGITransport로 ASGI 앱을 직접 호출한다.
테스트 세 개는 서로 데이터를 공유하지 않는다. 각 테스트 전에 테이블과 Redis가 비워진다.
"""

import httpx
import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

PASSWORD = "password12"
UNAUTHENTICATED = "인증이 필요합니다."
INVALID_CREDENTIALS = "이메일 또는 비밀번호가 올바르지 않습니다."
FORBIDDEN = "권한이 없습니다."
NOT_FOUND = "대상을 찾을 수 없습니다."
EMAIL_EXISTS = "이미 가입된 이메일입니다."
EMPTY_UPDATE = "변경할 필드가 없습니다."


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def assert_error(response: httpx.Response, status: int, detail: str) -> None:
    """도메인 오류 응답. 본문은 {"detail": "..."} 한 줄이다."""
    assert response.status_code == status, response.text
    assert response.json() == {"detail": detail}


def assert_invalid(response: httpx.Response) -> None:
    """요청 스키마 검증 실패. 422와 detail 배열이 있으면 통과한다."""
    assert response.status_code == 422, response.text
    assert response.json()["detail"]


async def register(client: httpx.AsyncClient, email: str, fullname: str) -> dict:
    """가입 성공(201). 이메일은 소문자로 저장되고, 응답에 비밀번호는 없다."""
    response = await client.post(
        "/users",
        json={"email": email, "password": PASSWORD, "fullname": fullname},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == email.strip().lower()
    assert body["fullname"] == fullname
    assert "password" not in body
    assert body["createdAt"].endswith("Z")
    return body


async def login(client: httpx.AsyncClient, email: str) -> dict:
    """로그인 성공(200). 액세스 토큰 5분, 리프레시 토큰 60분."""
    response = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tokenType"] == "bearer"
    assert body["accessToken"]
    assert body["refreshToken"]
    assert body["accessTokenExpiresIn"] == 300
    assert body["refreshTokenExpiresIn"] == 3600
    return body


async def create_board(client: httpx.AsyncClient, headers: dict[str, str], name: str, public: bool) -> dict:
    """인증된 사용자의 게시판 생성(201). public 값이 요청과 같아야 한다."""
    response = await client.post("/boards", json={"name": name, "public": public}, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == name
    assert body["public"] is public
    return body


async def create_post(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    board_id: int,
    title: str,
    content: str,
) -> dict:
    """보이는 게시판에 글 생성(201). 응답의 boardId, 제목, 본문이 요청과 같아야 한다."""
    response = await client.post(
        f"/boards/{board_id}/posts",
        json={"title": title, "content": content},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["boardId"] == board_id
    assert body["title"] == title
    assert body["content"] == content
    return body


async def test_public_and_private_boards_follow_the_reader(async_client: httpx.AsyncClient) -> None:
    """사용자 A가 공개·비공개 게시판을 만들고, 로그아웃한 뒤 사용자 B가 공개 게시판만 본다."""

    # 사용자 A 가입(201) 후 로그인(200). 이후 호출은 A의 액세스 토큰을 쓴다.
    user_a = await register(async_client, "a@example.com", "사용자A")
    tokens_a = await login(async_client, "a@example.com")
    headers_a = bearer(tokens_a["accessToken"])

    # A가 공개 게시판 a와 그 글, 비공개 게시판 b와 그 글을 만든다.
    # 게시판 ownerId와 글 authorId는 모두 A여야 한다.
    board_a = await create_board(async_client, headers_a, "게시판a", True)
    post_a = await create_post(async_client, headers_a, board_a["id"], "공개글", "공개 본문")
    board_b = await create_board(async_client, headers_a, "게시판b", False)
    post_b = await create_post(async_client, headers_a, board_b["id"], "비공개글", "비공개 본문")
    assert board_a["ownerId"] == user_a["id"]
    assert post_a["authorId"] == user_a["id"]
    assert post_b["authorId"] == user_a["id"]

    # A의 게시판 목록: 공개 a와 자신이 소유한 비공개 b가 모두 보인다.
    # 정렬은 최신순이라 나중에 만든 b가 a보다 앞이다.
    listed = await async_client.get("/boards", headers=headers_a)
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 2
    assert [item["name"] for item in listed.json()["items"]] == ["게시판b", "게시판a"]

    # A는 비공개 게시판 b의 글 목록에서 자신이 쓴 글을 본다.
    posts_b = await async_client.get(f"/boards/{board_b['id']}/posts", headers=headers_a)
    assert posts_b.status_code == 200, posts_b.text
    assert posts_b.json()["total"] == 1
    assert posts_b.json()["items"][0]["id"] == post_b["id"]

    # A는 비공개 게시판 b의 글 상세를 본다. 본문과 소속 게시판이 일치해야 한다.
    detail_b = await async_client.get(f"/posts/{post_b['id']}", headers=headers_a)
    assert detail_b.status_code == 200, detail_b.text
    assert detail_b.json()["content"] == "비공개 본문"
    assert detail_b.json()["boardId"] == board_b["id"]

    # A 로그아웃(204, 본문 없음). 액세스 토큰과 리프레시 토큰이 함께 폐기된다.
    logout = await async_client.post(
        "/auth/logout",
        json={"refreshToken": tokens_a["refreshToken"]},
        headers=headers_a,
    )
    assert logout.status_code == 204
    assert logout.content == b""
    # 폐기된 액세스 토큰으로 게시판 목록을 조회하면 401.
    assert_error(await async_client.get("/boards", headers=headers_a), 401, UNAUTHENTICATED)
    # 폐기된 토큰으로 비공개 게시판 b의 글 목록을 조회하면 401.
    assert_error(
        await async_client.get(f"/boards/{board_b['id']}/posts", headers=headers_a),
        401,
        UNAUTHENTICATED,
    )
    # 폐기된 토큰으로 b의 글 상세를 조회하면 401.
    assert_error(await async_client.get(f"/posts/{post_b['id']}", headers=headers_a), 401, UNAUTHENTICATED)
    # 폐기된 리프레시 토큰으로 재발급하면 401.
    assert_error(
        await async_client.post("/auth/refresh", json={"refreshToken": tokens_a["refreshToken"]}),
        401,
        UNAUTHENTICATED,
    )

    # 사용자 B 가입·로그인 후 공개 게시판 c 생성. c의 소유자는 B다.
    user_b = await register(async_client, "b@example.com", "사용자B")
    tokens_b = await login(async_client, "b@example.com")
    headers_b = bearer(tokens_b["accessToken"])
    board_c = await create_board(async_client, headers_b, "게시판c", True)
    assert board_c["ownerId"] == user_b["id"]

    # B의 게시판 목록: 공개 게시판 c, a만 있다. A의 비공개 게시판 b는 빠진다.
    # 최신순이라 c가 a보다 앞이다.
    visible = await async_client.get("/boards", headers=headers_b)
    assert visible.status_code == 200, visible.text
    assert visible.json()["total"] == 2
    assert [item["name"] for item in visible.json()["items"]] == ["게시판c", "게시판a"]

    # B는 공개 게시판 a의 글 목록에서 A가 쓴 글을 본다.
    posts_a = await async_client.get(f"/boards/{board_a['id']}/posts", headers=headers_b)
    assert posts_a.status_code == 200, posts_a.text
    assert posts_a.json()["total"] == 1
    assert posts_a.json()["items"][0]["id"] == post_a["id"]

    # B는 공개 게시판 a의 글 상세를 본다.
    detail_a = await async_client.get(f"/posts/{post_a['id']}", headers=headers_b)
    assert detail_a.status_code == 200, detail_a.text
    assert detail_a.json()["title"] == "공개글"
    assert detail_a.json()["boardId"] == board_a["id"]

    # B가 비공개 게시판 b의 글 목록·글 상세·게시판 상세를 조회하면, 존재 여부를 숨기기 위해 404.
    assert_error(await async_client.get(f"/boards/{board_b['id']}/posts", headers=headers_b), 404, NOT_FOUND)
    assert_error(await async_client.get(f"/posts/{post_b['id']}", headers=headers_b), 404, NOT_FOUND)
    assert_error(await async_client.get(f"/boards/{board_b['id']}", headers=headers_b), 404, NOT_FOUND)


async def test_only_the_owner_can_change_or_hide_content(async_client: httpx.AsyncClient) -> None:
    """소유자만 게시판·글을 수정·삭제할 수 있고, 비공개로 바꾸면 다른 사람에게서 숨는다."""

    # 이메일은 대소문자를 무시하고 저장된다. Owner@Example.com으로 가입하고 owner@example.com으로 로그인한다.
    owner = await register(async_client, "Owner@Example.com", "소유자")
    tokens = await login(async_client, "owner@example.com")
    headers = bearer(tokens["accessToken"])
    # 게시판이 하나도 없을 때 목록은 200이고 항목은 비어 있다.
    empty = await async_client.get("/boards", headers=headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    # 공개 게시판과 글 하나를 만든다. 게시판 소유자는 방금 가입한 사용자다.
    board = await create_board(async_client, headers, "공지", True)
    post = await create_post(async_client, headers, board["id"], "처음", "본문")
    assert board["ownerId"] == owner["id"]

    # 조회 API도 로그인이 필요하다. 토큰 없이 게시판 상세, 글 목록, 글 상세, 게시판 목록을 보면 401.
    assert_error(await async_client.get(f"/boards/{board['id']}"), 401, UNAUTHENTICATED)
    assert_error(await async_client.get(f"/boards/{board['id']}/posts"), 401, UNAUTHENTICATED)
    assert_error(await async_client.get(f"/posts/{post['id']}"), 401, UNAUTHENTICATED)
    assert_error(await async_client.get("/boards"), 401, UNAUTHENTICATED)

    # 다른 사용자가 로그인해 같은 공개 자원을 두 번 읽는다. 두 번째 응답은 캐시된 값과 같아야 한다.
    # 대상: 게시판 상세, 글 목록, 글 상세, 게시판 목록.
    other = await register(async_client, "other@example.com", "다른사람")
    other_tokens = await login(async_client, "other@example.com")
    other_headers = bearer(other_tokens["accessToken"])
    first_board = await async_client.get(f"/boards/{board['id']}", headers=other_headers)
    second_board = await async_client.get(f"/boards/{board['id']}", headers=other_headers)
    first_posts = await async_client.get(f"/boards/{board['id']}/posts", headers=other_headers)
    second_posts = await async_client.get(f"/boards/{board['id']}/posts", headers=other_headers)
    first_post = await async_client.get(f"/posts/{post['id']}", headers=other_headers)
    second_post = await async_client.get(f"/posts/{post['id']}", headers=other_headers)
    first_list = await async_client.get("/boards", headers=other_headers)
    second_list = await async_client.get("/boards", headers=other_headers)
    assert first_board.status_code == second_board.status_code == 200
    assert first_board.json() == second_board.json()
    assert first_posts.json() == second_posts.json()
    assert first_post.json()["content"] == second_post.json()["content"] == "본문"
    assert first_list.json() == second_list.json()
    assert [item["name"] for item in first_list.json()["items"]] == ["공지"]

    # 다른 사용자가 소유자의 게시판 이름 변경, 게시판 삭제, 글 제목 변경, 글 삭제를 시도하면 403.
    assert_error(
        await async_client.patch(f"/boards/{board['id']}", json={"name": "가로채기"}, headers=other_headers),
        403,
        FORBIDDEN,
    )
    assert_error(
        await async_client.delete(f"/boards/{board['id']}", headers=other_headers),
        403,
        FORBIDDEN,
    )
    assert_error(
        await async_client.patch(f"/posts/{post['id']}", json={"title": "가로채기"}, headers=other_headers),
        403,
        FORBIDDEN,
    )
    assert_error(
        await async_client.delete(f"/posts/{post['id']}", headers=other_headers),
        403,
        FORBIDDEN,
    )
    # 공개 게시판에는 다른 사용자도 글을 쓸 수 있다. 작성자는 그 사용자다.
    other_post = await create_post(async_client, other_headers, board["id"], "참여", "다른 본문")
    assert other_post["authorId"] == other["id"]
    # 게시판 소유자라도 다른 사람이 쓴 글은 삭제할 수 없다(403).
    assert_error(
        await async_client.delete(f"/posts/{other_post['id']}", headers=headers),
        403,
        FORBIDDEN,
    )

    # 리프레시로 새 토큰 쌍을 받는다. 이전 리프레시 토큰은 한 번 쓰면 폐기된다.
    refreshed = await async_client.post("/auth/refresh", json={"refreshToken": tokens["refreshToken"]})
    assert refreshed.status_code == 200, refreshed.text
    new_tokens = refreshed.json()
    assert new_tokens["accessToken"] != tokens["accessToken"]
    assert new_tokens["refreshToken"] != tokens["refreshToken"]
    # 이미 쓴 리프레시 토큰을 다시 쓰면 401.
    assert_error(
        await async_client.post("/auth/refresh", json={"refreshToken": tokens["refreshToken"]}),
        401,
        UNAUTHENTICATED,
    )
    # 액세스 토큰을 리프레시 토큰 자리에 넣으면 401.
    assert_error(
        await async_client.post("/auth/refresh", json={"refreshToken": tokens["accessToken"]}),
        401,
        UNAUTHENTICATED,
    )
    new_headers = bearer(new_tokens["accessToken"])

    # 갱신된 액세스 토큰으로 소유자가 게시판 이름과 글 제목·본문을 수정한다(200).
    renamed = await async_client.patch(f"/boards/{board['id']}", json={"name": "수정된공지"}, headers=new_headers)
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "수정된공지"
    assert renamed.json()["public"] is True
    edited = await async_client.patch(
        f"/posts/{post['id']}",
        json={"title": "수정된글", "content": "수정된 본문"},
        headers=new_headers,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title"] == "수정된글"
    assert edited.json()["content"] == "수정된 본문"
    # 바꿀 필드가 없는 PATCH는 게시판·글 모두 422.
    assert_error(await async_client.patch(f"/boards/{board['id']}", json={}, headers=new_headers), 422, EMPTY_UPDATE)
    assert_error(await async_client.patch(f"/posts/{post['id']}", json={}, headers=new_headers), 422, EMPTY_UPDATE)
    # 필드를 null로 지우면 스키마에서 422. 값은 바뀌지 않는다.
    assert_invalid(await async_client.patch(f"/boards/{board['id']}", json={"name": None}, headers=new_headers))
    assert_invalid(await async_client.patch(f"/posts/{post['id']}", json={"content": None}, headers=new_headers))

    # 작성자 본인이 자신의 글을 삭제하면 204. 이후 상세 조회는 404.
    removed = await async_client.delete(f"/posts/{other_post['id']}", headers=other_headers)
    assert removed.status_code == 204
    assert_error(await async_client.get(f"/posts/{other_post['id']}", headers=other_headers), 404, NOT_FOUND)

    # 소유자가 게시판을 비공개로 바꾼다.
    hidden = await async_client.patch(f"/boards/{board['id']}", json={"public": False}, headers=new_headers)
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["public"] is False
    # 다른 사용자가 게시판 상세, 글 목록, 글 상세를 보면 존재 여부를 숨기기 위해 404.
    assert_error(await async_client.get(f"/boards/{board['id']}", headers=other_headers), 404, NOT_FOUND)
    assert_error(await async_client.get(f"/boards/{board['id']}/posts", headers=other_headers), 404, NOT_FOUND)
    assert_error(await async_client.get(f"/posts/{post['id']}", headers=other_headers), 404, NOT_FOUND)
    # 다른 사용자가 비공개 게시판에 글을 쓰려고 하면 404.
    assert_error(
        await async_client.post(
            f"/boards/{board['id']}/posts",
            json={"title": "몰래", "content": "안 보임"},
            headers=other_headers,
        ),
        404,
        NOT_FOUND,
    )
    # 소유자는 비공개로 바꾼 뒤에도 자신의 글을 본다.
    owner_view = await async_client.get(f"/posts/{post['id']}", headers=new_headers)
    assert owner_view.status_code == 200, owner_view.text
    # 소유자 목록에는 비공개 게시판이 남고, 다른 사용자의 목록에서는 빠진다.
    owned_list = await async_client.get("/boards", headers=new_headers)
    assert [item["name"] for item in owned_list.json()["items"]] == ["수정된공지"]
    public_list = await async_client.get("/boards", headers=other_headers)
    assert public_list.json()["items"] == []
    assert public_list.json()["total"] == 0

    # 소유자가 자신의 글을 삭제한 뒤 조회하면 404. 이어서 게시판을 삭제하면 게시판 상세도 404.
    deleted_post = await async_client.delete(f"/posts/{post['id']}", headers=new_headers)
    assert deleted_post.status_code == 204
    assert_error(await async_client.get(f"/posts/{post['id']}", headers=new_headers), 404, NOT_FOUND)
    deleted_board = await async_client.delete(f"/boards/{board['id']}", headers=new_headers)
    assert deleted_board.status_code == 204
    assert_error(await async_client.get(f"/boards/{board['id']}", headers=new_headers), 404, NOT_FOUND)
    # 삭제된 게시판은 소유자 목록에도 없다.
    assert (await async_client.get("/boards", headers=new_headers)).json()["items"] == []

    # 소유자의 액세스 토큰과 다른 사용자의 리프레시 토큰을 섞어 로그아웃하면 401. 토큰은 폐기되지 않는다.
    assert_error(
        await async_client.post(
            "/auth/logout",
            json={"refreshToken": other_tokens["refreshToken"]},
            headers=new_headers,
        ),
        401,
        UNAUTHENTICATED,
    )
    # 리프레시 토큰을 Authorization에 넣고 로그아웃하면 401. 액세스 토큰만 로그아웃에 쓸 수 있다.
    assert_error(
        await async_client.post(
            "/auth/logout",
            json={"refreshToken": new_tokens["refreshToken"]},
            headers=bearer(new_tokens["refreshToken"]),
        ),
        401,
        UNAUTHENTICATED,
    )
    # 같은 사용자의 액세스 토큰과 리프레시 토큰으로 로그아웃하면 204.
    logged_out = await async_client.post(
        "/auth/logout",
        json={"refreshToken": new_tokens["refreshToken"]},
        headers=new_headers,
    )
    assert logged_out.status_code == 204
    # 이미 로그아웃한 토큰으로 다시 로그아웃하면 401.
    assert_error(
        await async_client.post(
            "/auth/logout",
            json={"refreshToken": new_tokens["refreshToken"]},
            headers=new_headers,
        ),
        401,
        UNAUTHENTICATED,
    )
    # 폐기된 액세스 토큰으로 목록 조회, 폐기된 리프레시 토큰으로 재발급은 모두 401.
    assert_error(await async_client.get("/boards", headers=new_headers), 401, UNAUTHENTICATED)
    assert_error(
        await async_client.post("/auth/refresh", json={"refreshToken": new_tokens["refreshToken"]}),
        401,
        UNAUTHENTICATED,
    )


async def test_invalid_input_is_rejected_and_public_posts_are_paged(async_client: httpx.AsyncClient) -> None:
    """형식에 맞지 않는 요청은 거절되고, 만들어진 공개 게시판과 글은 페이지로 조회된다."""

    # 서버 상태 확인. DB나 Redis를 검사하지 않고 항상 ok를 반환한다.
    health = await async_client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    # 가입 필드 검증 실패(422): 이메일 형식, 너무 짧은 비밀번호, 너무 긴 비밀번호, 너무 짧은 이름, 너무 긴 이름.
    assert_invalid(
        await async_client.post(
            "/users",
            json={"email": "not-an-email", "password": PASSWORD, "fullname": "홍길동"},
        )
    )
    assert_invalid(
        await async_client.post(
            "/users",
            json={"email": "short@example.com", "password": "short", "fullname": "홍길동"},
        )
    )
    assert_invalid(
        await async_client.post(
            "/users",
            json={"email": "long@example.com", "password": "x" * 21, "fullname": "홍길동"},
        )
    )
    assert_invalid(
        await async_client.post(
            "/users",
            json={"email": "name@example.com", "password": PASSWORD, "fullname": "김"},
        )
    )
    assert_invalid(
        await async_client.post(
            "/users",
            json={"email": "name2@example.com", "password": PASSWORD, "fullname": "가" * 21},
        )
    )

    # 같은 이메일을 대소문자만 바꿔 다시 가입하면 409.
    await register(async_client, "Owner@Example.com", "소유자")
    assert_error(
        await async_client.post(
            "/users",
            json={"email": "OWNER@example.com", "password": PASSWORD, "fullname": "다른이름"},
        ),
        409,
        EMAIL_EXISTS,
    )
    # 가입된 이메일에 틀린 비밀번호면 401. 계정이 있는지는 응답으로 구분되지 않는다.
    assert_error(
        await async_client.post("/auth/login", json={"email": "owner@example.com", "password": "wrong-password"}),
        401,
        INVALID_CREDENTIALS,
    )
    # 없는 이메일로 로그인해도 같은 401.
    assert_error(
        await async_client.post("/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}),
        401,
        INVALID_CREDENTIALS,
    )
    # 비밀번호가 가입 규칙보다 짧아도 로그인 요청 형식은 맞으면 401이다. 422가 아니다.
    assert_error(
        await async_client.post("/auth/login", json={"email": "owner@example.com", "password": "short"}),
        401,
        INVALID_CREDENTIALS,
    )

    # 여기서부터는 방금 가입한 사용자의 액세스 토큰을 쓴다.
    tokens = await login(async_client, "owner@example.com")
    headers = bearer(tokens["accessToken"])
    # 게시판이 하나도 없을 때 목록은 200이고 항목은 비어 있다.
    empty = await async_client.get("/boards", headers=headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    # 토큰 없이 게시판을 만들면 401.
    assert_error(await async_client.post("/boards", json={"name": "공지", "public": True}), 401, UNAUTHENTICATED)
    # 리프레시 토큰을 액세스 토큰처럼 Authorization에 넣으면 401.
    assert_error(
        await async_client.post(
            "/boards",
            json={"name": "공지", "public": True},
            headers=bearer(tokens["refreshToken"]),
        ),
        401,
        UNAUTHENTICATED,
    )
    # 서명이 깨진 토큰이면 401.
    assert_error(
        await async_client.post(
            "/boards",
            json={"name": "공지", "public": True},
            headers=bearer("not-a-token"),
        ),
        401,
        UNAUTHENTICATED,
    )
    # 게시판 이름이 너무 짧으면 422. public이 불리언이 아니면 422.
    assert_invalid(await async_client.post("/boards", json={"name": "ㅋ", "public": True}, headers=headers))
    assert_invalid(await async_client.post("/boards", json={"name": "공지", "public": "yes"}, headers=headers))
    # 액세스 토큰 없이 로그아웃하면 401. 리프레시 토큰이 본문에 있어도 같다.
    assert_error(
        await async_client.post("/auth/logout", json={"refreshToken": tokens["refreshToken"]}),
        401,
        UNAUTHENTICATED,
    )
    # 로그아웃 본문에 리프레시 토큰이 없으면 422.
    assert_invalid(await async_client.post("/auth/logout", json={}, headers=headers))
    # 빈 리프레시 토큰은 422, 토큰 형식이 아니면 401.
    assert_invalid(await async_client.post("/auth/refresh", json={"refreshToken": ""}))
    assert_error(await async_client.post("/auth/refresh", json={"refreshToken": "not-a-token"}), 401, UNAUTHENTICATED)

    # 공개 게시판 셋을 만든 순서대로 첫째, 둘째, 셋째. 각 게시판에 글을 하나씩 둔다.
    # 제목이 한 글자면 422라 글은 만들어지지 않는다.
    boards = []
    for name in ("첫째", "둘째", "셋째"):
        boards.append(await create_board(async_client, headers, name, True))
    for index, board in enumerate(boards):
        await create_post(async_client, headers, board["id"], f"글{index}", "본문")
        assert_invalid(
            await async_client.post(
                f"/boards/{board['id']}/posts",
                json={"title": "ㅋ", "content": "본문"},
                headers=headers,
            )
        )

    # 공개 목록은 최신순이다. limit 2, offset 1이면 둘째와 첫째만 남는다.
    # 같은 조회를 한 번 더 해도 응답은 같다.
    page = await async_client.get("/boards", params={"limit": 2, "offset": 1}, headers=headers)
    again = await async_client.get("/boards", params={"limit": 2, "offset": 1}, headers=headers)
    assert page.status_code == 200, page.text
    assert page.json() == again.json()
    assert page.json()["total"] == 3
    assert page.json()["limit"] == 2
    assert page.json()["offset"] == 1
    assert [item["name"] for item in page.json()["items"]] == ["둘째", "첫째"]

    # 첫째 게시판의 글은 하나다. limit 1인 목록을 두 번 조회해도 같은 글이 나온다.
    post_page = await async_client.get(
        f"/boards/{boards[0]['id']}/posts", params={"limit": 1, "offset": 0}, headers=headers
    )
    post_page_again = await async_client.get(
        f"/boards/{boards[0]['id']}/posts", params={"limit": 1, "offset": 0}, headers=headers
    )
    assert post_page.json() == post_page_again.json()
    assert post_page.json()["total"] == 1
    assert post_page.json()["items"][0]["title"] == "글0"

    # 페이지 파라미터가 범위를 벗어나면 422. limit은 1 이상 100 이하, offset은 0 이상.
    assert_invalid(await async_client.get("/boards", params={"limit": 0}, headers=headers))
    assert_invalid(await async_client.get("/boards", params={"limit": 101}, headers=headers))
    assert_invalid(await async_client.get("/boards", params={"offset": -1}, headers=headers))

    # 없는 게시판·글의 조회는 404.
    assert_error(await async_client.get("/boards/999999", headers=headers), 404, NOT_FOUND)
    assert_error(await async_client.get("/posts/999999", headers=headers), 404, NOT_FOUND)
    # 없는 게시판에 글을 쓰면 404.
    assert_error(
        await async_client.post(
            "/boards/999999/posts",
            json={"title": "없는판", "content": "본문"},
            headers=headers,
        ),
        404,
        NOT_FOUND,
    )
    # 없는 게시판의 수정·삭제는 404.
    assert_error(
        await async_client.patch("/boards/999999", json={"name": "없는판"}, headers=headers),
        404,
        NOT_FOUND,
    )
    assert_error(await async_client.delete("/boards/999999", headers=headers), 404, NOT_FOUND)
    # 없는 글의 수정·삭제는 404.
    assert_error(
        await async_client.patch("/posts/999999", json={"title": "없는글"}, headers=headers),
        404,
        NOT_FOUND,
    )
    assert_error(await async_client.delete("/posts/999999", headers=headers), 404, NOT_FOUND)
    # 토큰 없이 글을 지우면, 대상이 없어도 인증이 먼저라 401.
    assert_error(await async_client.delete("/posts/999999"), 401, UNAUTHENTICATED)

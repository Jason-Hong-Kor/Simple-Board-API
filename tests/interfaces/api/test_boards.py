import pytest

from tests.support.api import auth_header, login, register

pytestmark = pytest.mark.integration


def test_board_visibility_permissions_and_soft_delete(client, db_session) -> None:
    register(client)
    owner = login(client)
    register(client, "other@example.com", "다른사람")
    other = login(client, "other@example.com")

    created = client.post(
        "/boards",
        json={"name": "공개", "public": True},
        headers=auth_header(owner["accessToken"]),
    )
    private = client.post(
        "/boards",
        json={"name": "비공개", "public": False},
        headers=auth_header(owner["accessToken"]),
    )
    board_id = created.json()["id"]
    private_id = private.json()["id"]

    assert created.status_code == 201
    assert client.get(f"/boards/{board_id}").status_code == 401
    assert client.get(f"/boards/{board_id}", headers=auth_header(other["accessToken"])).status_code == 200
    assert client.get(f"/boards/{private_id}", headers=auth_header(owner["accessToken"])).status_code == 200
    assert client.get(f"/boards/{private_id}", headers=auth_header(other["accessToken"])).status_code == 404

    forbidden = client.patch(
        f"/boards/{board_id}",
        json={"name": "가로채기"},
        headers=auth_header(other["accessToken"]),
    )
    assert forbidden.status_code == 403

    deleted = client.delete(f"/boards/{board_id}", headers=auth_header(owner["accessToken"]))
    assert deleted.status_code == 204
    assert client.get(f"/boards/{board_id}", headers=auth_header(owner["accessToken"])).status_code == 404
    row = db_session.execute(text_deleted(board_id)).one()
    assert row.deleted_at is not None


def test_board_list_requires_login_and_pages(client) -> None:
    tokens = login_after_register(client)
    for name in ("하나", "둘째", "셋째"):
        response = client.post(
            "/boards",
            json={"name": name, "public": True},
            headers=auth_header(tokens["accessToken"]),
        )
        assert response.status_code == 201

    assert client.get("/boards").status_code == 401
    listed = client.get("/boards", params={"limit": 2, "offset": 1}, headers=auth_header(tokens["accessToken"]))

    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert len(body["items"]) == 2


def test_board_name_is_unique_among_active_boards(client) -> None:
    owner = login_after_register(client)
    register(client, "other@example.com", "다른사람")
    other = login(client, "other@example.com")
    headers = auth_header(owner["accessToken"])
    first = client.post("/boards", json={"name": "공지", "public": True}, headers=headers).json()
    second = client.post("/boards", json={"name": "자유", "public": False}, headers=headers).json()

    duplicate = client.post("/boards", json={"name": "공지", "public": False}, headers=auth_header(other["accessToken"]))
    renamed = client.patch(f"/boards/{second['id']}", json={"name": "공지"}, headers=headers)

    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "이미 사용 중인 게시판 이름입니다."}
    assert renamed.status_code == 409
    assert client.get(f"/boards/{second['id']}", headers=headers).json()["name"] == "자유"

    assert client.delete(f"/boards/{first['id']}", headers=headers).status_code == 204
    reused = client.post("/boards", json={"name": "공지", "public": True}, headers=headers)
    assert reused.status_code == 201


def test_board_list_sorts_by_post_count(client) -> None:
    tokens = login_after_register(client)
    headers = auth_header(tokens["accessToken"])
    boards = {
        name: client.post("/boards", json={"name": name, "public": True}, headers=headers).json()
        for name in ("첫째", "둘째", "셋째")
    }
    for name, count in (("첫째", 2), ("둘째", 0), ("셋째", 1)):
        for index in range(count):
            client.post(
                f"/boards/{boards[name]['id']}/posts",
                json={"title": f"글{index}", "content": "본문"},
                headers=headers,
            )
    removed = client.post(
        f"/boards/{boards['둘째']['id']}/posts", json={"title": "지울글", "content": "본문"}, headers=headers
    ).json()
    client.delete(f"/posts/{removed['id']}", headers=headers)

    by_count = client.get("/boards", params={"sort": "postCount"}, headers=headers)
    latest = client.get("/boards", headers=headers)

    assert by_count.status_code == 200
    assert [(item["name"], item["postCount"]) for item in by_count.json()["items"]] == [
        ("첫째", 2),
        ("셋째", 1),
        ("둘째", 0),
    ]
    assert [item["name"] for item in latest.json()["items"]] == ["셋째", "둘째", "첫째"]
    assert client.get(f"/boards/{boards['첫째']['id']}", headers=headers).json()["postCount"] == 2
    assert client.get("/boards", params={"sort": "name"}, headers=headers).status_code == 422


def text_deleted(board_id: int):
    from sqlalchemy import text

    return text("SELECT deleted_at FROM board WHERE id = :board_id").bindparams(board_id=board_id)


def login_after_register(client):
    register(client)
    return login(client)

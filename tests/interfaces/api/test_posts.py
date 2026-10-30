import pytest

from tests.support.api import auth_header, login, register

pytestmark = pytest.mark.integration


def test_post_permissions_soft_delete_and_missing_board(client, db_session) -> None:
    from sqlalchemy import text

    owner = _login(client, "owner@example.com", "소유자")
    author = _login(client, "author@example.com", "작성자")
    board = client.post(
        "/boards",
        json={"name": "공개", "public": True},
        headers=auth_header(owner["accessToken"]),
    ).json()

    missing = client.post(
        "/boards/999/posts",
        json={"title": "제목", "content": "본문"},
        headers=auth_header(author["accessToken"]),
    )
    created = client.post(
        f"/boards/{board['id']}/posts",
        json={"title": "제목", "content": "본문"},
        headers=auth_header(author["accessToken"]),
    )
    post_id = created.json()["id"]
    forbidden = client.patch(
        f"/posts/{post_id}",
        json={"title": "가로채기"},
        headers=auth_header(owner["accessToken"]),
    )
    updated = client.patch(
        f"/posts/{post_id}",
        json={"title": "수정"},
        headers=auth_header(author["accessToken"]),
    )
    anonymous = client.get(f"/posts/{post_id}")
    visible = client.get(f"/posts/{post_id}", headers=auth_header(owner["accessToken"]))
    deleted = client.delete(f"/posts/{post_id}", headers=auth_header(author["accessToken"]))

    assert missing.status_code == 404
    assert created.status_code == 201
    assert forbidden.status_code == 403
    assert updated.status_code == 200
    assert anonymous.status_code == 401
    assert visible.status_code == 200
    assert deleted.status_code == 204
    assert client.get(f"/posts/{post_id}", headers=auth_header(owner["accessToken"])).status_code == 404
    assert client.get("/posts/999", headers=auth_header(owner["accessToken"])).status_code == 404
    row = db_session.execute(text("SELECT deleted_at FROM post WHERE id = :post_id"), {"post_id": post_id}).one()
    assert row.deleted_at is not None


def test_private_board_hides_posts_from_other_users(client) -> None:
    owner = _login(client, "owner@example.com", "소유자")
    other = _login(client, "other@example.com", "다른사람")
    board = client.post(
        "/boards",
        json={"name": "공개", "public": True},
        headers=auth_header(owner["accessToken"]),
    ).json()
    post = client.post(
        f"/boards/{board['id']}/posts",
        json={"title": "제목", "content": "본문"},
        headers=auth_header(owner["accessToken"]),
    ).json()
    client.get(f"/posts/{post['id']}", headers=auth_header(other["accessToken"]))
    hidden = client.patch(
        f"/boards/{board['id']}",
        json={"public": False},
        headers=auth_header(owner["accessToken"]),
    )

    assert hidden.status_code == 200
    assert client.get(f"/boards/{board['id']}/posts", headers=auth_header(other["accessToken"])).status_code == 404
    assert client.get(f"/posts/{post['id']}", headers=auth_header(other["accessToken"])).status_code == 404
    assert client.get(f"/posts/{post['id']}", headers=auth_header(owner["accessToken"])).status_code == 200


def test_post_list_pagination(client) -> None:
    owner = _login(client, "owner@example.com", "소유자")
    board = client.post(
        "/boards",
        json={"name": "공개", "public": True},
        headers=auth_header(owner["accessToken"]),
    ).json()
    for index in range(3):
        response = client.post(
            f"/boards/{board['id']}/posts",
            json={"title": f"글{index}", "content": "본문"},
            headers=auth_header(owner["accessToken"]),
        )
        assert response.status_code == 201

    assert client.get(f"/boards/{board['id']}/posts").status_code == 401
    listed = client.get(
        f"/boards/{board['id']}/posts",
        params={"limit": 2, "offset": 1},
        headers=auth_header(owner["accessToken"]),
    )

    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert len(body["items"]) == 2


def _login(client, email: str, name: str) -> dict:
    register(client, email, name)
    return login(client, email)

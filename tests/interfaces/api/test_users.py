import pytest
from sqlalchemy import text

from tests.support.api import register

pytestmark = pytest.mark.integration


def test_sign_up_hides_password_and_stores_salt(client, db_session) -> None:
    created = register(client, "User@Example.com")

    assert created == {
        "id": created["id"],
        "email": "user@example.com",
        "fullname": "홍길동",
        "createdAt": created["createdAt"],
    }
    assert "password" not in created
    row = db_session.execute(
        text('SELECT password_salt, password_hash FROM "user" WHERE email = :email'),
        {"email": "user@example.com"},
    ).one()
    assert row.password_salt
    assert row.password_hash
    assert "password12" not in row.password_salt
    assert "password12" not in row.password_hash


def test_same_password_uses_different_salts(client, db_session) -> None:
    register(client, "one@example.com")
    register(client, "two@example.com")

    rows = db_session.execute(text('SELECT password_salt, password_hash FROM "user" ORDER BY id')).all()

    assert rows[0].password_salt != rows[1].password_salt
    assert rows[0].password_hash != rows[1].password_hash


def test_duplicate_email_returns_409(client) -> None:
    register(client)
    response = client.post(
        "/users",
        json={"email": "user@example.com", "password": "password12", "fullname": "다른사람"},
    )
    assert response.status_code == 409


def test_swagger_lists_operations(client) -> None:
    docs = client.get("/docs")
    spec = client.get("/openapi.json")

    assert docs.status_code == 200
    assert "swagger" in docs.text.lower()
    operation_ids = set()
    for path_item in spec.json()["paths"].values():
        for method, operation in path_item.items():
            if method in {"get", "post", "patch", "delete"}:
                operation_ids.add(operation["operationId"])
    assert {
        "signUp",
        "login",
        "logout",
        "refreshTokens",
        "createBoard",
        "updateBoard",
        "deleteBoard",
        "getBoard",
        "listBoards",
        "createPost",
        "updatePost",
        "deletePost",
        "getPost",
        "listPosts",
    } <= operation_ids

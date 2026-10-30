import pytest

from tests.support.api import auth_header, login, register

pytestmark = pytest.mark.integration


def test_login_returns_expiring_token_pair_and_rejects_bad_password(client) -> None:
    register(client)

    tokens = login(client)
    rejected = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong-password"})

    assert tokens["tokenType"] == "bearer"
    assert tokens["accessTokenExpiresIn"] == 300
    assert tokens["refreshTokenExpiresIn"] == 3600
    assert rejected.status_code == 401


def test_refresh_rotates_tokens_and_rejects_the_previous_refresh_token(client) -> None:
    register(client)
    original = login(client)

    refreshed = client.post("/auth/refresh", json={"refreshToken": original["refreshToken"]})
    reused = client.post("/auth/refresh", json={"refreshToken": original["refreshToken"]})
    access_as_refresh = client.post("/auth/refresh", json={"refreshToken": original["accessToken"]})

    assert refreshed.status_code == 200
    body = refreshed.json()
    assert body["accessToken"] != original["accessToken"]
    assert body["refreshToken"] != original["refreshToken"]
    assert reused.status_code == 401
    assert access_as_refresh.status_code == 401


def test_protected_api_accepts_only_a_live_access_token(client) -> None:
    register(client)
    tokens = login(client)

    missing = client.post("/boards", json={"name": "공지", "public": True})
    with_refresh = client.post(
        "/boards",
        json={"name": "공지", "public": True},
        headers=auth_header(tokens["refreshToken"]),
    )
    with_access = client.post(
        "/boards",
        json={"name": "공지", "public": True},
        headers=auth_header(tokens["accessToken"]),
    )

    assert missing.status_code == 401
    assert with_refresh.status_code == 401
    assert with_access.status_code == 201


def test_logout_revokes_access_and_refresh_tokens(client) -> None:
    register(client)
    tokens = login(client)

    logout = client.post(
        "/auth/logout",
        json={"refreshToken": tokens["refreshToken"]},
        headers=auth_header(tokens["accessToken"]),
    )
    reused_access = client.post(
        "/boards",
        json={"name": "공지", "public": True},
        headers=auth_header(tokens["accessToken"]),
    )
    reused_refresh = client.post("/auth/refresh", json={"refreshToken": tokens["refreshToken"]})

    assert logout.status_code == 204
    assert logout.content == b""
    assert reused_access.status_code == 401
    assert reused_refresh.status_code == 401

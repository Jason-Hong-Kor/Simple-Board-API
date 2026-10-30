from fastapi.testclient import TestClient


def register(client: TestClient, email: str = "user@example.com", fullname: str = "홍길동") -> dict:
    response = client.post("/users", json={"email": email, "password": "password12", "fullname": fullname})
    assert response.status_code == 201, response.text
    return response.json()


def login(client: TestClient, email: str = "user@example.com") -> dict:
    response = client.post("/auth/login", json={"email": email, "password": "password12"})
    assert response.status_code == 200, response.text
    return response.json()


def auth_header(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}

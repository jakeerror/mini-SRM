from tests.conftest import APPROVER_EMAIL, PASSWORD, REQUESTER_EMAIL

API = "/api/v1"


async def test_login_success(client):
    r = await client.post(
        f"{API}/auth/login", json={"email": REQUESTER_EMAIL, "password": PASSWORD}
    )
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    assert r.json()["access_token"]


async def test_login_wrong_password(client):
    r = await client.post(
        f"{API}/auth/login", json={"email": REQUESTER_EMAIL, "password": "wrong"}
    )
    assert r.status_code == 401


async def test_login_unknown_user(client):
    r = await client.post(
        f"{API}/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert r.status_code == 401


async def test_me_returns_current_user(client, approver_headers):
    r = await client.get(f"{API}/auth/me", headers=approver_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == APPROVER_EMAIL
    assert body["role"] == "approver"
    assert "hashed_password" not in body


async def test_protected_endpoint_requires_token(client):
    r = await client.get(f"{API}/requests")
    assert r.status_code == 401


async def test_invalid_token_rejected(client):
    r = await client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401

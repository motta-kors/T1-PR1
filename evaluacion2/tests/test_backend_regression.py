"""Regression tests against the running gateway; use an isolated test stack."""
import os
from uuid import UUID, uuid4
import httpx

BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")

def test_operation_id_is_generated_by_gateway():
    supplied = str(uuid4())
    r = httpx.get(BASE + "/api/v1/products", headers={"X-Operation-ID": supplied}, timeout=10)
    assert r.status_code == 200
    actual = r.headers["X-Operation-ID"]
    assert str(UUID(actual)) == actual
    assert actual != supplied

def test_error_has_operation_id():
    r = httpx.get(BASE + "/api/v1/orders", timeout=10)
    assert r.status_code == 401
    UUID(r.headers["X-Operation-ID"])
    assert "detail" in r.json()

def test_invalid_credentials_same_response():
    email = f"regression-{uuid4().hex}@example.test"
    password = "RegressionPassword2026!"
    with httpx.Client(base_url=BASE, timeout=15) as client:
        r = client.post("/api/v1/auth/register", json={"email": email, "name": "Regression", "password": password})
        assert r.status_code == 201, r.text
        a = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword2026!"})
        b = client.post("/api/v1/auth/login", json={"email": f"missing-{uuid4().hex}@example.test", "password": "WrongPassword2026!"})
        assert a.status_code == b.status_code == 401
        assert a.json() == b.json()
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200
        headers = {"Authorization": "Bearer " + r.json()["access_token"]}
        assert client.post("/api/v1/auth/logout", headers=headers, json={}).status_code == 200
        assert client.get("/api/v1/orders", headers=headers).status_code == 401

def test_login_email_length():
    r = httpx.post(BASE + "/api/v1/auth/login", json={"email": "x"*151, "password": "test"}, timeout=10)
    assert r.status_code == 422

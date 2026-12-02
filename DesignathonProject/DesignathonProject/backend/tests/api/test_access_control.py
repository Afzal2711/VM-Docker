"""Every route needs a valid session, and role-restricted routes refuse the wrong role."""

import pytest

PROTECTED = [
    ("GET", "/api/auth/me"),
    ("GET", "/api/users"),
    ("GET", "/api/circulars"),
    ("POST", "/api/circulars"),
    ("GET", "/api/circulars/1"),
    ("DELETE", "/api/circulars/1"),
    ("GET", "/api/circulars/1/source"),
    ("GET", "/api/circulars/1/clauses"),
    ("GET", "/api/circulars/1/obligations"),
    ("GET", "/api/circulars/1/events"),
    ("POST", "/api/circulars/1/reprocess"),
    ("GET", "/api/circulars/1/gaps"),
    ("GET", "/api/circulars/1/gaps/summary"),
    ("POST", "/api/circulars/1/gap-analysis"),
    ("GET", "/api/circulars/1/export"),
    ("GET", "/api/circulars/1/action-plan"),
    ("POST", "/api/circulars/1/action-plan"),
    ("GET", "/api/findings"),
    ("GET", "/api/findings/1"),
    ("PATCH", "/api/findings/1/review"),
    ("GET", "/api/actions"),
    ("PATCH", "/api/actions/ACT-0001-001"),
    ("GET", "/api/owners"),
    ("GET", "/api/audit"),
    ("POST", "/api/audit"),
    ("POST", "/api/assistant/ask"),
    ("GET", "/api/assistant/history"),
    ("POST", "/api/graph/extract"),
    ("POST", "/api/graph/ingest"),
    ("GET", "/api/graph/summary"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_routes_refuse_anonymous_requests(client, method, path):
    response = client.request(method, path)
    assert response.status_code == 401, f"{method} {path} answered {response.status_code}"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(("method", "path"), PROTECTED[:6])
def test_routes_refuse_forged_tokens(client, method, path):
    response = client.request(method, path, headers={"Authorization": "Bearer eyJzdWIiOjF9.forged"})
    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/api/users"),
    ("POST", "/api/users"),
    ("PATCH", "/api/users/1"),
    ("DELETE", "/api/circulars/1"),
    ("POST", "/api/graph/extract"),
    ("POST", "/api/graph/ingest"),
])
def test_admin_routes_refuse_officers(client, officer, method, path):
    assert client.request(method, path, headers=officer, json={}).status_code == 403


def test_finding_sign_off_refuses_administrators(client, admin):
    response = client.patch("/api/findings/1/review", headers=admin, json={"decision": "approved"})
    assert response.status_code == 403


def test_admin_can_list_users(client, admin):
    response = client.get("/api/users", headers=admin)
    assert response.status_code == 200
    assert {"Compliance Officer", "Administrator"} <= {user["role"] for user in response.json()}
    assert all("password_hash" not in user for user in response.json())


def test_health_is_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_not_published(client, path):
    assert client.get(path).status_code == 404

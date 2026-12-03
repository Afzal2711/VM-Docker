"""CORS, host checking, security headers and error hygiene on the real app."""

from config import _allowed_hosts


def test_allowed_origin_gets_cors_headers(client):
    response = client.options("/api/circulars", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in response.headers


def test_other_origins_get_no_cors_grant(client):
    response = client.options("/api/circulars", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "GET",
    })
    assert "access-control-allow-origin" not in response.headers


def test_untrusted_host_header_is_refused(client):
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_render_hostname_is_added_to_allowed_hosts(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "localhost,127.0.0.1")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "aegis-docker.onrender.com")

    assert _allowed_hosts() == ("localhost", "127.0.0.1", "aegis-docker.onrender.com")


def test_responses_carry_security_headers(client, officer):
    headers = client.get("/api/circulars", headers=officer).headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "content-security-policy" in headers
    assert "server" not in headers


def test_validation_errors_do_not_echo_internals(client, officer):
    response = client.get("/api/audit", headers=officer, params={"limit": 999999})
    assert response.status_code == 422
    assert "Traceback" not in response.text


def test_unknown_record_is_a_clean_404(client, officer):
    response = client.get("/api/circulars/999999", headers=officer)
    assert response.status_code == 404
    assert response.json() == {"detail": "Circular 999999 not found"}

from conftest import OFFICER_EMAIL, PASSWORD, read_log


def test_every_response_carries_a_request_id(client):
    response = client.get("/api/health")
    assert len(response.headers["x-request-id"]) == 32


def test_a_well_formed_upstream_request_id_is_kept(client):
    response = client.get("/api/health", headers={"X-Request-ID": "gateway-req-0001"})
    assert response.headers["x-request-id"] == "gateway-req-0001"


def test_a_malformed_upstream_request_id_is_replaced(client):
    response = client.get("/api/health", headers={"X-Request-ID": "bad id\twith spaces"})
    assert response.headers["x-request-id"] != "bad id\twith spaces"


def test_requests_are_written_to_the_access_log_without_query_strings(client, officer):
    response = client.get("/api/circulars?secret-ish=value", headers=officer)
    request_id = response.headers["x-request-id"]
    line = next(line for line in read_log("access.log").splitlines() if request_id in line)
    assert "GET /api/circulars 200" in line
    assert "secret-ish" not in line


def test_failed_sign_in_is_a_security_event_without_the_password_or_full_email(client):
    client.post("/api/auth/login", json={"email": OFFICER_EMAIL, "password": "Wrong-Password-123"})
    security = read_log("security.log")
    assert "Failed sign-in for a***@arthveda.in" in security
    assert "Wrong-Password-123" not in read_log("app.log")
    assert OFFICER_EMAIL not in security


def test_successful_sign_in_is_recorded(client):
    client.post("/api/auth/login", json={"email": OFFICER_EMAIL, "password": PASSWORD})
    assert "signed in from" in read_log("security.log")


def test_denied_requests_are_security_events(client, officer):
    client.delete("/api/circulars/999999", headers=officer)
    assert "Request refused with 403: DELETE /api/circulars/999999" in read_log("security.log")


def test_browser_errors_are_written_to_the_frontend_log(client):
    response = client.post(
        "/api/client-logs",
        json={"message": "TypeError: x is undefined\nforged line", "source": "/review", "stack": "at App.jsx:10"},
    )
    assert response.status_code == 204
    frontend = read_log("frontend.log")
    assert "TypeError: x is undefined\\nforged line | source=/review" in frontend
    assert "forged line\n" not in frontend


def test_browser_error_reports_are_validated(client):
    assert client.post("/api/client-logs", json={"message": ""}).status_code == 422
    assert client.post("/api/client-logs", json={"message": "x", "level": "critical"}).status_code == 422
    assert client.post("/api/client-logs", json={"message": "x" * 2001}).status_code == 422


def test_browser_error_reports_are_rate_limited_per_address(client):
    codes = [client.post("/api/client-logs", json={"message": f"error {n}"}).status_code for n in range(4)]
    assert codes == [204, 204, 204, 429]

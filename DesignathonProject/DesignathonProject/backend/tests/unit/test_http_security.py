"""Security headers and the request size cap, on a minimal app so only the middleware is under test."""

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from utils.http_security import BodySizeLimitMiddleware, SecurityHeadersMiddleware


def _client(max_bytes: int = 100, **kwargs) -> TestClient:
    app = FastAPI()

    @app.post("/echo")
    async def echo(request: Request):
        return {"size": len(await request.body())}

    @app.get("/plain")
    async def plain():
        return {"ok": True}

    app.add_middleware(BodySizeLimitMiddleware, max_bytes=max_bytes)
    app.add_middleware(SecurityHeadersMiddleware)
    return TestClient(app, **kwargs)


def test_security_headers_are_added():
    headers = _client().get("/plain").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["cache-control"] == "no-store"
    assert "default-src 'none'" in headers["content-security-policy"]
    assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_hsts_only_over_https():
    assert "strict-transport-security" not in _client().get("/plain").headers
    secure = _client(base_url="https://testserver").get("/plain").headers
    assert secure["strict-transport-security"].startswith("max-age=")


def test_docs_get_a_policy_that_lets_swagger_load():
    response = _client().get("/docs")
    assert "cdn.jsdelivr.net" in response.headers["content-security-policy"]


def test_body_under_the_limit_passes():
    response = _client().post("/echo", content=b"x" * 100)
    assert response.status_code == 200
    assert response.json() == {"size": 100}


def test_declared_oversized_body_is_refused_before_reading():
    response = _client().post("/echo", content=b"x" * 101)
    assert response.status_code == 413
    assert response.json() == {"detail": "The request is too large."}
    assert response.headers["x-content-type-options"] == "nosniff"


def test_streamed_oversized_body_is_refused():
    def chunks():
        for _ in range(5):
            yield b"x" * 40

    assert _client().post("/echo", content=chunks()).status_code == 413


def test_invalid_content_length_is_refused():
    response = _client().post("/echo", content=b"x", headers={"content-length": "abc"})
    assert response.status_code == 413

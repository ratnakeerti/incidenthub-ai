
from fastapi.testclient import TestClient

from backend.main import app
from backend.core.config import get_settings


def test_security_headers(client):

    response = client.get("/health")

    assert response.headers[
        "X-Content-Type-Options"
    ] == "nosniff"

    assert response.headers[
        "X-Frame-Options"
    ] == "DENY"

    assert response.headers[
        "Referrer-Policy"
    ] == "no-referrer"


def test_request_id(client):

    response = client.get("/health")

    assert response.headers.get("X-Request-ID")


def test_unique_request_ids(client):

    first = client.get("/health")

    second = client.get("/health")

    assert first.headers["X-Request-ID"] != (
        second.headers["X-Request-ID"]
    )


def test_sensitive_api_cache_control(client):

    response = client.get("/api/v1/incidents")

    assert response.headers[
        "Cache-Control"
    ] == "no-store"


def test_allowed_cors_origin(client):

    origin = "http://localhost:5173"

    response = client.options(
        "/api/v1/incidents",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET"
        }
    )

    assert response.status_code == 200

    assert response.headers[
        "Access-Control-Allow-Origin"
    ] == origin


def test_disallowed_cors_origin(client):

    response = client.options(
        "/api/v1/incidents",
        headers={
            "Origin": "https://untrusted.example.com",
            "Access-Control-Request-Method": "GET"
        }
    )

    assert response.status_code == 400

    assert "Access-Control-Allow-Origin" not in (
        response.headers
    )


def test_api_rate_limit(monkeypatch):

    settings = get_settings()

    monkeypatch.setattr(
        settings,
        "rate_limit_enabled",
        True
    )

    monkeypatch.setattr(
        settings,
        "rate_limit_requests",
        2
    )

    # Use a fresh middleware stack.
    monkeypatch.setattr(
        app,
        "middleware_stack",
        None
    )

    monkeypatch.setattr(
        "backend.core.rate_limiter.time.monotonic",
        lambda: 10
    )

    with TestClient(app) as client:

        first = client.get("/api/v1/incidents")

        second = client.get("/api/v1/incidents")

        third = client.get("/api/v1/incidents")

        assert first.status_code == 401

        assert second.status_code == 401

        assert third.status_code == 429

        assert third.headers.get("Retry-After")

        assert third.headers.get("X-Request-ID")

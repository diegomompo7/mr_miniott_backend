import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import ValidationError

from mr_miniott_backend.core.config import CorsSettings
from mr_miniott_backend.core.cors import add_cors
from mr_miniott_backend.main import app

FRONTEND = "https://cms.example.com"


@pytest.fixture
def cors_client() -> TestClient:
    test_app = FastAPI()
    add_cors(test_app, [FRONTEND])

    @test_app.get("/ping")
    async def ping() -> dict[str, str]:
        return {"status": "ok"}

    return TestClient(test_app)


def preflight(client: TestClient, origin: str, method: str = "PATCH", headers: str = "authorization") -> Response:
    return client.options(
        "/ping",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": headers,
        },
    )


def test_main_app_has_cors_middleware() -> None:
    assert any(middleware.cls is CORSMiddleware for middleware in app.user_middleware)


def test_preflight_from_frontend_is_allowed(cors_client: TestClient) -> None:
    response = preflight(cors_client, FRONTEND)

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-credentials" not in response.headers


def test_preflight_from_other_origin_is_rejected(cors_client: TestClient) -> None:
    response = preflight(cors_client, "https://evil.example.com")

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_preflight_with_unlisted_method_is_rejected(cors_client: TestClient) -> None:
    response = preflight(cors_client, FRONTEND, method="PUT")

    assert response.status_code == 400


def test_response_to_frontend_carries_allow_origin(cors_client: TestClient) -> None:
    response = cors_client.get("/ping", headers={"Origin": FRONTEND})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND


def test_response_to_other_origin_has_no_allow_origin(cors_client: TestClient) -> None:
    response = cors_client.get("/ping", headers={"Origin": "https://evil.example.com"})

    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", []),
        ("http://localhost:5173", ["http://localhost:5173"]),
        ("https://cms.example.com, http://localhost:5173", ["https://cms.example.com", "http://localhost:5173"]),
    ],
)
def test_cors_allow_origins_is_comma_separated(
    monkeypatch: pytest.MonkeyPatch, value: str, expected: list[str]
) -> None:
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", value)

    assert CorsSettings(_env_file=None).cors_allow_origins == expected


def test_cors_allow_origins_defaults_to_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORS_ALLOW_ORIGINS", raising=False)

    assert CorsSettings(_env_file=None).cors_allow_origins == []


@pytest.mark.parametrize("value", ["*", "https://cms.example.com/", "https://cms.example.com/admin", "cms.example.com"])
def test_invalid_cors_origin_is_rejected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", value)

    with pytest.raises(ValidationError) as error:
        CorsSettings(_env_file=None)

    assert value not in str(error.value)

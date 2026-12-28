from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ALLOWED_METHODS = ["GET", "POST", "PATCH", "DELETE"]
ALLOWED_HEADERS = ["Authorization", "Content-Type"]


def add_cors(app: FastAPI, allow_origins: list[str]) -> None:
    """Let the listed frontend origins call the API from the browser with a Bearer token (no cookies)."""
    app.add_middleware(
        CORSMiddleware, allow_origins=allow_origins, allow_methods=ALLOWED_METHODS, allow_headers=ALLOWED_HEADERS
    )

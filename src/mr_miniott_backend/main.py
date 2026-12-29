from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from mr_miniott_backend.auth.dependencies import create_jwks_client
from mr_miniott_backend.auth.router import router as auth_router
from mr_miniott_backend.catalog.router import admin_router as catalog_admin_router
from mr_miniott_backend.catalog.router import public_router as catalog_public_router
from mr_miniott_backend.core.config import CorsSettings, get_settings
from mr_miniott_backend.core.cors import add_cors
from mr_miniott_backend.core.logging_config import configure_logging
from mr_miniott_backend.db.session import SessionDep, create_engine
from mr_miniott_backend.videos.providers.factory import open_video_provider
from mr_miniott_backend.videos.router import admin_router as videos_admin_router
from mr_miniott_backend.videos.router import public_router as videos_public_router
from mr_miniott_backend.videos.router import webhook_router as videos_webhook_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    app.state.jwks_client = create_jwks_client(settings)
    async with open_video_provider(settings) as video_provider:
        app.state.video_provider = video_provider
        yield
    await engine.dispose()


app = FastAPI(title="MR MiniOTT Backend", lifespan=lifespan)
add_cors(app, CorsSettings().cors_allow_origins)


app.include_router(auth_router)
app.include_router(catalog_public_router)
app.include_router(catalog_admin_router)
app.include_router(videos_public_router)
app.include_router(videos_admin_router)
app.include_router(videos_webhook_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db")
async def health_db(session: SessionDep) -> dict[str, str]:
    await session.execute(text("select 1"))
    return {"status": "ok"}

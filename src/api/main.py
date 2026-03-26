"""FastAPI application with lifespan management."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes.agents import router as agents_router
from .routes.tasks import router as tasks_router
from .routes.traces import router as traces_router
from .websocket import router as ws_router
from ..tools.registry import ToolRegistry
from ..observability.logger import configure_logging, get_logger

logger = get_logger(__name__)

# Global state shared across routes
app_state: dict[str, Any] = {
    "registry": None,
    "agents": {},
    "results": {},
    "tracers": {},
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: set up and tear down shared resources."""
    configure_logging(level="INFO")
    logger.info("Starting Agent Forge API server")

    # Initialize tool registry with defaults
    registry = ToolRegistry()
    registry.create_default_registry()
    app_state["registry"] = registry

    logger.info("Registered tools: %s", registry.list_names())
    yield

    logger.info("Shutting down Agent Forge API server")
    app_state.clear()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Agent Forge",
        description="Multi-Tool AI Agent Framework API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount routers
    app.include_router(agents_router, prefix="/api/agents", tags=["agents"])
    app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
    app.include_router(traces_router, prefix="/api/traces", tags=["traces"])
    app.include_router(ws_router, tags=["websocket"])

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()

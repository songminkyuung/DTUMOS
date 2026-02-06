"""
FastAPI Application for DTUMOS REST API.

Provides:
- REST endpoints for simulation and algorithm management
- WebSocket for real-time progress updates
- MCP bridge for tool compatibility
- Async task handling with background workers

Usage:
    # Run directly
    python -m dtumos.api.main

    # Or via uvicorn
    uvicorn dtumos.api.main:app --reload

    # Or via CLI
    dtumos-api
"""

import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional
import logging

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Ensure project root is in path
def _setup_project_path():
    current = Path.cwd()
    while current != current.parent:
        if (current / 'pyproject.toml').exists():
            if str(current) not in sys.path:
                sys.path.insert(0, str(current))
            os.chdir(current)
            return current
        current = current.parent
    return None


PROJECT_ROOT = _setup_project_path()


# ============== Models ==============

class SimulationRequest(BaseModel):
    """Request model for running simulation."""
    region: str = "Seongnam, South Korea"
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440
    dispatch_mode: str = "in_order"
    algorithm_name: Optional[str] = None
    fast_routing: bool = False


class SimulationResponse(BaseModel):
    """Response model for simulation result."""
    simulation_id: str
    status: str
    parameters: Dict[str, Any]
    results: Optional[Dict[str, Any]] = None
    output_path: Optional[str] = None


class ExperimentRequest(BaseModel):
    """Request model for A/B experiment."""
    name: str = "experiment"
    algorithms: list[str]
    taxis: int = 100
    time_start: int = 1080
    time_end: int = 1440


class OptimizationRequest(BaseModel):
    """Request model for algorithm optimization."""
    objective: str
    constraints: list[str] = []
    algorithm_type: str = "dispatch"
    max_iterations: int = 3


class AlgorithmCreateRequest(BaseModel):
    """Request model for creating algorithm."""
    name: str
    algorithm_type: str
    code: str
    description: str = ""


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    project_root: Optional[str] = None


# ============== Application ==============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("DTUMOS API starting...")
    yield
    # Shutdown
    logger.info("DTUMOS API shutting down...")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title="DTUMOS API",
        description="REST API for DTUMOS Urban Mobility Simulation System",
        version="2.0.0",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    from dtumos.api.routers import simulation, algorithm, agent, data
    app.include_router(simulation.router, prefix="/api/simulation", tags=["Simulation"])
    app.include_router(algorithm.router, prefix="/api/algorithm", tags=["Algorithm"])
    app.include_router(agent.router, prefix="/api/agent", tags=["Agent"])
    app.include_router(data.router, prefix="/api/data", tags=["Data"])

    # Health endpoint
    @app.get("/health", response_model=HealthResponse)
    async def health_check():
        """Health check endpoint."""
        return HealthResponse(
            status="healthy",
            version="2.0.0",
            project_root=str(PROJECT_ROOT) if PROJECT_ROOT else None,
        )

    @app.get("/")
    async def root():
        """Root endpoint with API info."""
        return {
            "name": "DTUMOS API",
            "version": "2.0.0",
            "docs": "/docs",
            "health": "/health",
            "endpoints": {
                "simulation": "/api/simulation",
                "algorithm": "/api/algorithm",
                "agent": "/api/agent",
                "data": "/api/data",
            }
        }

    return app


# Create app instance
app = create_app()


def main():
    """Entry point for the API server."""
    import uvicorn

    host = os.environ.get("DTUMOS_API_HOST", "0.0.0.0")
    port = int(os.environ.get("DTUMOS_API_PORT", "8000"))
    reload = os.environ.get("DTUMOS_API_RELOAD", "false").lower() == "true"

    print(f"""
    ╔═══════════════════════════════════════════════╗
    ║         DTUMOS REST API Server                ║
    ╠═══════════════════════════════════════════════╣
    ║  URL: http://{host}:{port}                    ║
    ║  Docs: http://{host}:{port}/docs              ║
    ╚═══════════════════════════════════════════════╝
    """)

    uvicorn.run(
        "dtumos.api.main:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    main()

"""
DTUMOS REST API

Provides HTTP REST API and WebSocket endpoints for:
- Running simulations
- Managing algorithms
- Streaming progress updates
- Agentic optimization workflows

Usage:
    # Start server
    dtumos-api

    # Or programmatically
    from dtumos.api import create_app
    app = create_app()
"""

from dtumos.api.main import create_app, main

__all__ = ["create_app", "main"]

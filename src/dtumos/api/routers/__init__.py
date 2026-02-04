"""
API Routers for DTUMOS REST API.

Routers:
- simulation: Simulation endpoints
- algorithm: Algorithm management endpoints
- agent: Agentic AI endpoints
"""

from dtumos.api.routers import simulation, algorithm, agent

__all__ = ["simulation", "algorithm", "agent"]

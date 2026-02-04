"""
MCP module - Model Context Protocol server for LLM agents.

Usage:
    # Run as module
    python -m dtumos.mcp.server

    # Or via installed command
    dtumos-mcp

Tools provided:
    - run_simulation: Run taxi simulation
    - list_simulations: List available simulations
    - get_simulation_summary: Get summary statistics
    - analyze_simulation: Analyze and get insights
    - get_config: Get current configuration
    - compare_simulations: Compare two simulations
"""

from .server import server, run

__all__ = ["server", "run"]

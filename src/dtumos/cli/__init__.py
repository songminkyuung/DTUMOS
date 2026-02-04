"""
CLI module - Command-line interface.

Usage:
    dtumos run [OPTIONS]      # Run simulation
    dtumos viz [OPTIONS]      # Launch visualization
    dtumos preprocess [OPTIONS]  # Preprocess data only
    dtumos config show        # Show configuration
"""

from .main import main

__all__ = ["main"]

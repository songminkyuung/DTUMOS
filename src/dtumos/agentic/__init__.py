"""
DTUMOS Agentic AI System

This module provides AI-powered algorithm generation, optimization,
and automated simulation workflows.

Core Components:
    - Base Algorithms: Abstract classes for dispatch, relocation, multimodal algorithms
    - Schemas: Pydantic models for algorithm I/O data standards
    - Registry: Algorithm registration and discovery system
    - Generator: LLM-based code generation
    - Validator: AST-based safety validation
    - Sandbox: Safe execution environment
    - Agents: LangGraph-based planning and execution agents

Usage:
    from dtumos.agentic import (
        DispatchAlgorithm,
        RelocationAlgorithm,
        MultimodalAlgorithm,
        AlgorithmRegistry,
        AlgorithmInput,
        AlgorithmOutput,
    )

    # Register a custom algorithm
    @AlgorithmRegistry.register
    class MyDispatcher(DispatchAlgorithm):
        ...
"""

__version__ = "0.1.0"

# Base algorithm classes
from dtumos.agentic.base_algorithms import (
    BaseAlgorithm,
    DispatchAlgorithm,
    RelocationAlgorithm,
    MultimodalAlgorithm,
)

# Input/Output schemas
from dtumos.agentic.schemas import (
    AlgorithmInput,
    AlgorithmOutput,
    DispatchInput,
    DispatchOutput,
    RelocationInput,
    RelocationOutput,
    MultimodalInput,
    MultimodalOutput,
)

# Registry
from dtumos.agentic.registry import AlgorithmRegistry

__all__ = [
    # Base classes
    "BaseAlgorithm",
    "DispatchAlgorithm",
    "RelocationAlgorithm",
    "MultimodalAlgorithm",
    # Schemas
    "AlgorithmInput",
    "AlgorithmOutput",
    "DispatchInput",
    "DispatchOutput",
    "RelocationInput",
    "RelocationOutput",
    "MultimodalInput",
    "MultimodalOutput",
    # Registry
    "AlgorithmRegistry",
]

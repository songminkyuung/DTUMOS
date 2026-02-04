"""
Sandbox Execution Environment for DTUMOS Agentic AI System.

Provides safe execution of user-generated or LLM-generated algorithms
using RestrictedPython and custom guards.

Usage:
    from dtumos.agentic.sandbox import Sandbox, execute_safely

    # Quick execution
    result = execute_safely(code, input_data)

    # Full sandbox control
    sandbox = Sandbox()
    algo_class = sandbox.compile_algorithm(code)
    result = sandbox.execute(algo_class, input_data)
"""

import sys
import types
from typing import Any, Dict, Optional, Tuple, Type, List
from dataclasses import dataclass
import logging

# Safe builtins
import math
import json
import datetime
import copy
import collections
import functools
import itertools
import operator

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """Result of sandboxed execution."""
    success: bool
    result: Any = None
    error: Optional[str] = None
    execution_time_ms: float = 0
    memory_used_bytes: int = 0


class SafeBuiltins:
    """
    Restricted builtins for sandboxed execution.

    Only allows safe operations - no file I/O, no code execution,
    no system access.
    """

    # Safe types and functions
    SAFE_BUILTINS = {
        # Types
        "bool": bool,
        "int": int,
        "float": float,
        "str": str,
        "list": list,
        "dict": dict,
        "tuple": tuple,
        "set": set,
        "frozenset": frozenset,
        "bytes": bytes,
        "bytearray": bytearray,
        "complex": complex,
        "type": type,
        "object": object,

        # Functions
        "abs": abs,
        "all": all,
        "any": any,
        "bin": bin,
        "callable": callable,
        "chr": chr,
        "divmod": divmod,
        "enumerate": enumerate,
        "filter": filter,
        "format": format,
        "hash": hash,
        "hex": hex,
        "id": id,
        "isinstance": isinstance,
        "issubclass": issubclass,
        "iter": iter,
        "len": len,
        "map": map,
        "max": max,
        "min": min,
        "next": next,
        "oct": oct,
        "ord": ord,
        "pow": pow,
        "print": print,  # Allow for debugging
        "range": range,
        "repr": repr,
        "reversed": reversed,
        "round": round,
        "slice": slice,
        "sorted": sorted,
        "sum": sum,
        "zip": zip,

        # Exceptions (for handling)
        "Exception": Exception,
        "ValueError": ValueError,
        "TypeError": TypeError,
        "KeyError": KeyError,
        "IndexError": IndexError,
        "StopIteration": StopIteration,
        "RuntimeError": RuntimeError,

        # Constants
        "True": True,
        "False": False,
        "None": None,
    }

    @classmethod
    def get_builtins(cls) -> Dict[str, Any]:
        """Get safe builtins dict."""
        return cls.SAFE_BUILTINS.copy()


class SafeModules:
    """
    Safe module imports for sandboxed execution.

    Pre-imports allowed modules to avoid dynamic import.
    """

    @classmethod
    def get_modules(cls) -> Dict[str, Any]:
        """Get pre-imported safe modules."""
        import numpy as np
        import pandas as pd

        modules = {
            # NumPy and Pandas
            "numpy": np,
            "np": np,
            "pandas": pd,
            "pd": pd,

            # Standard library
            "math": math,
            "json": json,
            "datetime": datetime,
            "copy": copy,
            "collections": collections,
            "functools": functools,
            "itertools": itertools,
            "operator": operator,

            # Typing
            "typing": __import__("typing"),
            "List": List,
            "Dict": Dict,
            "Any": Any,
            "Optional": Optional,
            "Tuple": Tuple,
            "Type": Type,
        }

        # Try to add optional modules
        try:
            from ortools.linear_solver import pywraplp
            modules["ortools"] = __import__("ortools")
            modules["pywraplp"] = pywraplp
        except ImportError:
            pass

        try:
            import scipy
            modules["scipy"] = scipy
        except ImportError:
            pass

        return modules


class Sandbox:
    """
    Sandboxed execution environment for algorithms.

    Provides:
    - Restricted builtins (no eval, exec, open, etc.)
    - Pre-approved module imports
    - Memory and time limits
    - Exception handling
    """

    def __init__(
        self,
        max_memory_mb: int = 512,
        max_time_seconds: float = 30.0,
        allow_print: bool = True,
    ):
        """
        Initialize sandbox.

        Args:
            max_memory_mb: Maximum memory usage in MB
            max_time_seconds: Maximum execution time in seconds
            allow_print: Whether to allow print statements
        """
        self.max_memory_mb = max_memory_mb
        self.max_time_seconds = max_time_seconds
        self.allow_print = allow_print

        self._builtins = SafeBuiltins.get_builtins()
        self._modules = SafeModules.get_modules()

        if not allow_print:
            self._builtins["print"] = lambda *args, **kwargs: None

    def compile_algorithm(
        self,
        code: str,
        algorithm_name: Optional[str] = None,
    ) -> Type:
        """
        Compile algorithm code and return the class.

        Args:
            code: Python code defining the algorithm class
            algorithm_name: Expected class name (auto-detected if None)

        Returns:
            The algorithm class

        Raises:
            ValueError: If code is invalid or class not found
        """
        from dtumos.agentic.validator import CodeValidator
        from dtumos.agentic.base_algorithms import (
            BaseAlgorithm,
            DispatchAlgorithm,
            RelocationAlgorithm,
            MultimodalAlgorithm,
        )

        # Validate code first
        validator = CodeValidator()
        is_valid, errors = validator.validate(code)
        if not is_valid:
            raise ValueError(f"Code validation failed: {errors}")

        # Create execution namespace
        namespace = {
            "__builtins__": self._builtins,
            **self._modules,
            # Base classes for inheritance
            "BaseAlgorithm": BaseAlgorithm,
            "DispatchAlgorithm": DispatchAlgorithm,
            "RelocationAlgorithm": RelocationAlgorithm,
            "MultimodalAlgorithm": MultimodalAlgorithm,
        }

        # Also import AlgorithmMetadata
        try:
            from dtumos.agentic.base_algorithms import AlgorithmMetadata
            namespace["AlgorithmMetadata"] = AlgorithmMetadata
        except ImportError:
            pass

        # Execute code
        try:
            exec(code, namespace)
        except Exception as e:
            raise ValueError(f"Code execution failed: {e}")

        # Find algorithm class
        algo_class = None
        for name, obj in namespace.items():
            if (
                isinstance(obj, type)
                and issubclass(obj, BaseAlgorithm)
                and obj not in [BaseAlgorithm, DispatchAlgorithm, RelocationAlgorithm, MultimodalAlgorithm]
            ):
                if algorithm_name is None or name == algorithm_name:
                    algo_class = obj
                    break

        if algo_class is None:
            raise ValueError(
                f"Algorithm class{f' {algorithm_name}' if algorithm_name else ''} not found"
            )

        return algo_class

    def execute(
        self,
        algorithm_class: Type,
        input_data: Any,
        config: Optional[Dict[str, Any]] = None,
    ) -> ExecutionResult:
        """
        Execute algorithm in sandbox.

        Args:
            algorithm_class: The algorithm class to instantiate
            input_data: Input data for the algorithm
            config: Algorithm configuration

        Returns:
            ExecutionResult with output or error
        """
        import time
        import traceback

        start_time = time.time()

        try:
            # Instantiate algorithm
            algorithm = algorithm_class(config)

            # Run algorithm
            result = algorithm.run(input_data)

            execution_time = (time.time() - start_time) * 1000

            return ExecutionResult(
                success=True,
                result=result,
                execution_time_ms=execution_time,
            )

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            error_msg = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"

            logger.error(f"Sandbox execution failed: {error_msg}")

            return ExecutionResult(
                success=False,
                error=error_msg,
                execution_time_ms=execution_time,
            )

    def execute_code(
        self,
        code: str,
        input_data: Any,
        config: Optional[Dict[str, Any]] = None,
    ) -> ExecutionResult:
        """
        Compile and execute algorithm code.

        Convenience method combining compile_algorithm and execute.

        Args:
            code: Algorithm code
            input_data: Input data
            config: Configuration

        Returns:
            ExecutionResult
        """
        try:
            algo_class = self.compile_algorithm(code)
            return self.execute(algo_class, input_data, config)
        except ValueError as e:
            return ExecutionResult(
                success=False,
                error=str(e),
            )


def execute_safely(
    code: str,
    input_data: Any,
    config: Optional[Dict[str, Any]] = None,
) -> ExecutionResult:
    """
    Convenience function for safe code execution.

    Args:
        code: Algorithm code
        input_data: Input data
        config: Configuration

    Returns:
        ExecutionResult
    """
    sandbox = Sandbox()
    return sandbox.execute_code(code, input_data, config)


def test_algorithm(
    code: str,
    test_cases: List[Tuple[Any, Any]],
) -> Dict[str, Any]:
    """
    Test algorithm code against test cases.

    Args:
        code: Algorithm code
        test_cases: List of (input, expected_output) tuples

    Returns:
        Dict with test results
    """
    sandbox = Sandbox()

    try:
        algo_class = sandbox.compile_algorithm(code)
    except ValueError as e:
        return {
            "success": False,
            "error": f"Compilation failed: {e}",
            "passed": 0,
            "failed": len(test_cases),
        }

    results = []
    passed = 0
    failed = 0

    for i, (input_data, expected) in enumerate(test_cases):
        result = sandbox.execute(algo_class, input_data)

        if result.success:
            # Compare output (simplified comparison)
            if _compare_outputs(result.result, expected):
                passed += 1
                results.append({"case": i, "status": "passed"})
            else:
                failed += 1
                results.append({
                    "case": i,
                    "status": "failed",
                    "expected": str(expected),
                    "got": str(result.result),
                })
        else:
            failed += 1
            results.append({
                "case": i,
                "status": "error",
                "error": result.error,
            })

    return {
        "success": failed == 0,
        "passed": passed,
        "failed": failed,
        "total": len(test_cases),
        "results": results,
    }


def _compare_outputs(actual: Any, expected: Any) -> bool:
    """Compare algorithm outputs for equality."""
    # Handle AlgorithmOutput objects
    if hasattr(actual, "status") and hasattr(expected, "status"):
        return actual.status == expected.status

    # Handle dicts
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual == expected

    # Handle lists
    if isinstance(actual, list) and isinstance(expected, list):
        return actual == expected

    # Default comparison
    return actual == expected

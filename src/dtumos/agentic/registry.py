"""
Algorithm Registry for DTUMOS Agentic AI System.

The registry provides:
- Algorithm registration (via decorator or direct call)
- Discovery and listing of available algorithms
- Algorithm instantiation by name
- Version management

Usage:
    from dtumos.agentic import AlgorithmRegistry, DispatchAlgorithm

    # Register via decorator
    @AlgorithmRegistry.register
    class MyDispatcher(DispatchAlgorithm):
        ...

    # Register with custom name
    @AlgorithmRegistry.register(name="custom_name")
    class AnotherDispatcher(DispatchAlgorithm):
        ...

    # List algorithms
    AlgorithmRegistry.list_all()
    # {'dispatch': ['MyDispatcher', 'custom_name'], 'relocation': [...], ...}

    # Get algorithm
    algo = AlgorithmRegistry.get("dispatch", "MyDispatcher")
"""

from typing import Dict, List, Type, Optional, Any, Union, Callable
from dataclasses import dataclass, field
import logging

from dtumos.agentic.base_algorithms import (
    BaseAlgorithm,
    DispatchAlgorithm,
    RelocationAlgorithm,
    MultimodalAlgorithm,
    AlgorithmMetadata,
)

logger = logging.getLogger(__name__)


@dataclass
class RegisteredAlgorithm:
    """Container for registered algorithm information."""
    name: str
    algorithm_class: Type[BaseAlgorithm]
    algorithm_type: str
    metadata: AlgorithmMetadata
    is_builtin: bool = False
    source: str = "user"  # "user", "builtin", "generated"


class AlgorithmRegistry:
    """
    Central registry for all DTUMOS algorithms.

    Thread-safe singleton pattern for global algorithm management.
    """

    _algorithms: Dict[str, Dict[str, RegisteredAlgorithm]] = {
        "dispatch": {},
        "relocation": {},
        "multimodal": {},
    }
    _instances: Dict[str, BaseAlgorithm] = {}
    _initialized: bool = False

    @classmethod
    def _ensure_initialized(cls):
        """Initialize registry with built-in algorithms."""
        if cls._initialized:
            return

        # Register built-in algorithms
        cls._register_builtins()
        cls._initialized = True

    @classmethod
    def _register_builtins(cls):
        """Register built-in algorithms."""
        # Import and register built-in dispatch algorithms
        try:
            from dtumos.agentic.builtins import (
                FIFODispatcher,
                NearestDispatcher,
                ORToolsDispatcher,
            )
            for algo_class in [FIFODispatcher, NearestDispatcher, ORToolsDispatcher]:
                cls._register_class(algo_class, is_builtin=True)
        except ImportError:
            # Builtins not available yet, skip
            pass

    @classmethod
    def register(
        cls,
        algorithm_or_name: Union[Type[BaseAlgorithm], str, None] = None,
        *,
        name: Optional[str] = None,
        version: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Union[Type[BaseAlgorithm], Callable[[Type[BaseAlgorithm]], Type[BaseAlgorithm]]]:
        """
        Register an algorithm class with the registry.

        Can be used as a decorator with or without arguments:

            @AlgorithmRegistry.register
            class MyAlgo(DispatchAlgorithm):
                ...

            @AlgorithmRegistry.register(name="custom", tags=["fast"])
            class MyAlgo2(DispatchAlgorithm):
                ...

            # Or direct registration
            AlgorithmRegistry.register(MyAlgo)

        Args:
            algorithm_or_name: Algorithm class or custom name
            name: Custom registration name (default: class name)
            version: Algorithm version (default: "1.0.0")
            description: Algorithm description
            tags: List of tags for discovery

        Returns:
            The registered class (for decorator use)
        """
        cls._ensure_initialized()

        def decorator(algo_class: Type[BaseAlgorithm]) -> Type[BaseAlgorithm]:
            cls._register_class(
                algo_class,
                name=name,
                version=version,
                description=description,
                tags=tags,
            )
            return algo_class

        # Handle different calling patterns
        if algorithm_or_name is None:
            # @AlgorithmRegistry.register() with kwargs
            return decorator
        elif isinstance(algorithm_or_name, str):
            # @AlgorithmRegistry.register("custom_name")
            return lambda cls_: decorator(cls_) if name is None else decorator(cls_)
        elif isinstance(algorithm_or_name, type) and issubclass(algorithm_or_name, BaseAlgorithm):
            # @AlgorithmRegistry.register without parens, or direct call
            return decorator(algorithm_or_name)
        else:
            raise ValueError(f"Invalid argument type: {type(algorithm_or_name)}")

    @classmethod
    def _register_class(
        cls,
        algo_class: Type[BaseAlgorithm],
        *,
        name: Optional[str] = None,
        version: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_builtin: bool = False,
    ):
        """Internal method to register an algorithm class."""
        # Determine algorithm type from class
        if issubclass(algo_class, DispatchAlgorithm):
            algo_type = "dispatch"
        elif issubclass(algo_class, RelocationAlgorithm):
            algo_type = "relocation"
        elif issubclass(algo_class, MultimodalAlgorithm):
            algo_type = "multimodal"
        else:
            algo_type = getattr(algo_class, "algorithm_type", "unknown")

        if algo_type not in cls._algorithms:
            cls._algorithms[algo_type] = {}

        # Create metadata
        reg_name = name or algo_class.__name__
        metadata = AlgorithmMetadata(
            name=reg_name,
            version=version or "1.0.0",
            description=description or algo_class.__doc__ or "No description",
            tags=tags or [],
        )

        # Create registration
        registration = RegisteredAlgorithm(
            name=reg_name,
            algorithm_class=algo_class,
            algorithm_type=algo_type,
            metadata=metadata,
            is_builtin=is_builtin,
            source="builtin" if is_builtin else "user",
        )

        cls._algorithms[algo_type][reg_name] = registration
        logger.debug(f"Registered algorithm: {reg_name} ({algo_type})")

    @classmethod
    def get(
        cls,
        algo_type: str,
        name: str,
        config: Optional[Dict[str, Any]] = None,
    ) -> BaseAlgorithm:
        """
        Get an algorithm instance by type and name.

        Args:
            algo_type: Algorithm type ("dispatch", "relocation", "multimodal")
            name: Registered algorithm name
            config: Optional configuration dict

        Returns:
            Algorithm instance

        Raises:
            KeyError: If algorithm not found
        """
        cls._ensure_initialized()

        if algo_type not in cls._algorithms:
            raise KeyError(f"Unknown algorithm type: {algo_type}")

        if name not in cls._algorithms[algo_type]:
            available = list(cls._algorithms[algo_type].keys())
            raise KeyError(
                f"Algorithm '{name}' not found in {algo_type}. "
                f"Available: {available}"
            )

        registration = cls._algorithms[algo_type][name]
        return registration.algorithm_class(config)

    @classmethod
    def get_class(cls, algo_type: str, name: str) -> Type[BaseAlgorithm]:
        """Get algorithm class without instantiation."""
        cls._ensure_initialized()

        if algo_type not in cls._algorithms:
            raise KeyError(f"Unknown algorithm type: {algo_type}")

        if name not in cls._algorithms[algo_type]:
            raise KeyError(f"Algorithm '{name}' not found in {algo_type}")

        return cls._algorithms[algo_type][name].algorithm_class

    @classmethod
    def list_all(cls) -> Dict[str, List[str]]:
        """
        List all registered algorithms by type.

        Returns:
            Dict mapping algorithm type to list of names
        """
        cls._ensure_initialized()
        return {
            algo_type: list(algos.keys())
            for algo_type, algos in cls._algorithms.items()
        }

    @classmethod
    def list_by_type(cls, algo_type: str) -> List[str]:
        """List algorithms of a specific type."""
        cls._ensure_initialized()
        if algo_type not in cls._algorithms:
            return []
        return list(cls._algorithms[algo_type].keys())

    @classmethod
    def get_info(cls, algo_type: str, name: str) -> Dict[str, Any]:
        """
        Get detailed information about a registered algorithm.

        Returns:
            Dict with name, type, metadata, etc.
        """
        cls._ensure_initialized()

        if algo_type not in cls._algorithms or name not in cls._algorithms[algo_type]:
            return {}

        reg = cls._algorithms[algo_type][name]
        return {
            "name": reg.name,
            "type": reg.algorithm_type,
            "version": reg.metadata.version,
            "description": reg.metadata.description,
            "tags": reg.metadata.tags,
            "is_builtin": reg.is_builtin,
            "source": reg.source,
        }

    @classmethod
    def search(
        cls,
        query: Optional[str] = None,
        algo_type: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for algorithms matching criteria.

        Args:
            query: Search string (matches name and description)
            algo_type: Filter by algorithm type
            tags: Filter by tags (any match)

        Returns:
            List of matching algorithm info dicts
        """
        cls._ensure_initialized()
        results = []

        types_to_search = [algo_type] if algo_type else cls._algorithms.keys()

        for atype in types_to_search:
            if atype not in cls._algorithms:
                continue

            for name, reg in cls._algorithms[atype].items():
                # Check query match
                if query:
                    query_lower = query.lower()
                    name_match = query_lower in name.lower()
                    desc_match = query_lower in reg.metadata.description.lower()
                    if not (name_match or desc_match):
                        continue

                # Check tags match
                if tags:
                    if not any(t in reg.metadata.tags for t in tags):
                        continue

                results.append(cls.get_info(atype, name))

        return results

    @classmethod
    def unregister(cls, algo_type: str, name: str) -> bool:
        """
        Unregister an algorithm.

        Args:
            algo_type: Algorithm type
            name: Algorithm name

        Returns:
            True if removed, False if not found
        """
        cls._ensure_initialized()

        if algo_type in cls._algorithms and name in cls._algorithms[algo_type]:
            del cls._algorithms[algo_type][name]
            logger.debug(f"Unregistered algorithm: {name} ({algo_type})")
            return True
        return False

    @classmethod
    def clear(cls, keep_builtins: bool = True):
        """
        Clear all registered algorithms.

        Args:
            keep_builtins: If True, keep built-in algorithms
        """
        for algo_type in cls._algorithms:
            if keep_builtins:
                cls._algorithms[algo_type] = {
                    name: reg for name, reg in cls._algorithms[algo_type].items()
                    if reg.is_builtin
                }
            else:
                cls._algorithms[algo_type] = {}

    @classmethod
    def register_generated(
        cls,
        code: str,
        name: str,
        algo_type: str,
        metadata: Optional[AlgorithmMetadata] = None,
    ) -> Type[BaseAlgorithm]:
        """
        Register a dynamically generated algorithm from code string.

        Used by the code generator to register LLM-generated algorithms.

        Args:
            code: Python code defining the algorithm class
            name: Algorithm name
            algo_type: Algorithm type
            metadata: Optional metadata

        Returns:
            The generated algorithm class

        Raises:
            ValueError: If code is invalid or class not found
        """
        # Create execution namespace with base classes
        namespace = {
            "BaseAlgorithm": BaseAlgorithm,
            "DispatchAlgorithm": DispatchAlgorithm,
            "RelocationAlgorithm": RelocationAlgorithm,
            "MultimodalAlgorithm": MultimodalAlgorithm,
            "np": __import__("numpy"),
            "pd": __import__("pandas"),
            "List": List,
            "Dict": Dict,
            "Tuple": __import__("typing").Tuple,
            "Any": Any,
            "Optional": Optional,
        }

        # Execute code in namespace
        exec(code, namespace)

        # Find the algorithm class
        algo_class = None
        for obj in namespace.values():
            if (
                isinstance(obj, type)
                and issubclass(obj, BaseAlgorithm)
                and obj not in [BaseAlgorithm, DispatchAlgorithm, RelocationAlgorithm, MultimodalAlgorithm]
            ):
                algo_class = obj
                break

        if algo_class is None:
            raise ValueError(f"No algorithm class found in generated code")

        # Register with generated source
        cls._register_class(algo_class, name=name)
        cls._algorithms[algo_type][name].source = "generated"

        return algo_class

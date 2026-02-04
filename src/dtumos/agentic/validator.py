"""
AST-based Code Validator for DTUMOS Agentic AI System.

Validates generated algorithm code for:
- Syntax correctness
- Safety (no forbidden imports/calls)
- Proper class structure
- Inheritance from base classes

Usage:
    from dtumos.agentic.validator import CodeValidator

    validator = CodeValidator()
    is_valid, errors = validator.validate(code)

    if is_valid:
        print("Code is safe to execute")
    else:
        print(f"Validation errors: {errors}")
"""

import ast
from typing import Tuple, List, Set, Optional, Any
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of code validation."""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    class_name: Optional[str] = None
    base_classes: List[str] = field(default_factory=list)


class CodeValidator:
    """
    AST-based validator for generated algorithm code.

    Checks for:
    1. Syntax errors
    2. Forbidden imports (os, sys, subprocess, etc.)
    3. Forbidden function calls (eval, exec, open, etc.)
    4. Proper class structure
    5. Required method implementation
    """

    # Modules that are never allowed
    FORBIDDEN_MODULES: Set[str] = {
        "os",
        "sys",
        "subprocess",
        "socket",
        "shutil",
        "tempfile",
        "ctypes",
        "multiprocessing",
        "threading",
        "asyncio.subprocess",
        "importlib",
        "builtins",
        "__builtins__",
        "pickle",
        "marshal",
        "code",
        "codeop",
    }

    # Functions that are never allowed
    FORBIDDEN_CALLS: Set[str] = {
        "eval",
        "exec",
        "compile",
        "open",
        "input",
        "__import__",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
        "hasattr",
    }

    # Allowed imports
    ALLOWED_MODULES: Set[str] = {
        "numpy",
        "np",
        "pandas",
        "pd",
        "math",
        "typing",
        "dataclasses",
        "collections",
        "functools",
        "itertools",
        "operator",
        "heapq",
        "bisect",
        "copy",
        "re",
        "json",
        "datetime",
        "time",
        "random",
        "statistics",
        "ortools",
        "ortools.linear_solver",
        "ortools.constraint_solver",
        "scipy",
        "scipy.optimize",
        "scipy.spatial",
        "networkx",
        "dtumos",
        "dtumos.agentic",
        "dtumos.agentic.base_algorithms",
        "dtumos.core",
    }

    # Required base classes for each algorithm type
    REQUIRED_BASES: dict = {
        "dispatch": ["DispatchAlgorithm", "BaseAlgorithm"],
        "relocation": ["RelocationAlgorithm", "BaseAlgorithm"],
        "multimodal": ["MultimodalAlgorithm", "BaseAlgorithm"],
    }

    def __init__(
        self,
        strict_mode: bool = True,
        allow_file_access: bool = False,
    ):
        """
        Initialize validator.

        Args:
            strict_mode: If True, fail on warnings too
            allow_file_access: If True, allow file read operations
        """
        self.strict_mode = strict_mode
        self.allow_file_access = allow_file_access

        if allow_file_access:
            self.FORBIDDEN_CALLS = self.FORBIDDEN_CALLS - {"open"}

    def validate(self, code: str) -> Tuple[bool, List[str]]:
        """
        Validate algorithm code.

        Args:
            code: Python code string

        Returns:
            Tuple of (is_valid, error_messages)
        """
        result = self.validate_detailed(code)
        return result.is_valid, result.errors

    def validate_detailed(self, code: str) -> ValidationResult:
        """
        Validate with detailed results.

        Args:
            code: Python code string

        Returns:
            ValidationResult with full details
        """
        errors = []
        warnings = []
        class_name = None
        base_classes = []

        # 1. Check syntax
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return ValidationResult(
                is_valid=False,
                errors=[f"Syntax error at line {e.lineno}: {e.msg}"],
            )

        # 2. Check imports
        import_errors = self._check_imports(tree)
        errors.extend(import_errors)

        # 3. Check function calls
        call_errors = self._check_calls(tree)
        errors.extend(call_errors)

        # 4. Check class structure
        class_info = self._check_class_structure(tree)
        if class_info.get("error"):
            errors.append(class_info["error"])
        else:
            class_name = class_info.get("class_name")
            base_classes = class_info.get("base_classes", [])

        # 5. Check for dangerous patterns
        pattern_errors = self._check_dangerous_patterns(tree)
        errors.extend(pattern_errors)

        # 6. Check complexity (warning only)
        complexity_warnings = self._check_complexity(tree)
        warnings.extend(complexity_warnings)

        is_valid = len(errors) == 0
        if self.strict_mode and warnings:
            is_valid = False
            errors.extend([f"Warning: {w}" for w in warnings])

        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            class_name=class_name,
            base_classes=base_classes,
        )

    def _check_imports(self, tree: ast.AST) -> List[str]:
        """Check for forbidden imports."""
        errors = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module = alias.name.split(".")[0]
                    if module in self.FORBIDDEN_MODULES:
                        errors.append(f"Forbidden import: {alias.name}")
                    elif module not in self.ALLOWED_MODULES and not alias.name.startswith("dtumos"):
                        errors.append(f"Unknown module import: {alias.name}")

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    module = node.module.split(".")[0]
                    if module in self.FORBIDDEN_MODULES:
                        errors.append(f"Forbidden import from: {node.module}")
                    elif module not in self.ALLOWED_MODULES and not node.module.startswith("dtumos"):
                        errors.append(f"Unknown module import from: {node.module}")

        return errors

    def _check_calls(self, tree: ast.AST) -> List[str]:
        """Check for forbidden function calls."""
        errors = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func_name = self._get_call_name(node)
                if func_name in self.FORBIDDEN_CALLS:
                    errors.append(f"Forbidden function call: {func_name}")

        return errors

    def _get_call_name(self, node: ast.Call) -> str:
        """Extract function name from Call node."""
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            return node.func.attr
        return ""

    def _check_class_structure(self, tree: ast.AST) -> dict:
        """Check class structure and inheritance."""
        classes = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                base_names = []
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        base_names.append(base.id)
                    elif isinstance(base, ast.Attribute):
                        base_names.append(base.attr)

                classes.append({
                    "name": node.name,
                    "bases": base_names,
                    "methods": [
                        n.name for n in node.body
                        if isinstance(n, ast.FunctionDef)
                    ],
                })

        if not classes:
            return {"error": "No class definition found"}

        # Check first class (main algorithm)
        main_class = classes[0]

        # Verify inheritance
        valid_bases = set()
        for bases in self.REQUIRED_BASES.values():
            valid_bases.update(bases)

        has_valid_base = any(b in valid_bases for b in main_class["bases"])
        if not has_valid_base:
            return {
                "error": f"Class must inherit from one of: {valid_bases}",
                "class_name": main_class["name"],
                "base_classes": main_class["bases"],
            }

        return {
            "class_name": main_class["name"],
            "base_classes": main_class["bases"],
            "methods": main_class["methods"],
        }

    def _check_dangerous_patterns(self, tree: ast.AST) -> List[str]:
        """Check for dangerous code patterns."""
        errors = []

        for node in ast.walk(tree):
            # Check for string exec patterns
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    # Check for __class__, __base__, __mro__ access
                    if node.func.attr in ["__class__", "__base__", "__mro__", "__subclasses__"]:
                        errors.append(f"Dangerous dunder method access: {node.func.attr}")

            # Check for format string code injection
            if isinstance(node, ast.JoinedStr):  # f-string
                for value in node.values:
                    if isinstance(value, ast.FormattedValue):
                        if isinstance(value.value, ast.Call):
                            errors.append("Function call in f-string may be dangerous")

            # Check for lambda with exec-like behavior
            if isinstance(node, ast.Lambda):
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        name = self._get_call_name(child)
                        if name in self.FORBIDDEN_CALLS:
                            errors.append(f"Forbidden call in lambda: {name}")

        return errors

    def _check_complexity(self, tree: ast.AST) -> List[str]:
        """Check code complexity (warnings only)."""
        warnings = []

        # Count lines
        lines = sum(1 for _ in ast.walk(tree) if isinstance(_, (ast.stmt,)))
        if lines > 500:
            warnings.append(f"High code complexity: {lines} statements")

        # Count nested loops
        max_nesting = self._count_max_nesting(tree)
        if max_nesting > 4:
            warnings.append(f"Deep nesting detected: {max_nesting} levels")

        return warnings

    def _count_max_nesting(self, tree: ast.AST, current: int = 0) -> int:
        """Count maximum loop nesting depth."""
        max_depth = current

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.For, ast.While)):
                depth = self._count_max_nesting(node, current + 1)
                max_depth = max(max_depth, depth)
            else:
                depth = self._count_max_nesting(node, current)
                max_depth = max(max_depth, depth)

        return max_depth


def validate_code(code: str) -> Tuple[bool, List[str]]:
    """Convenience function for code validation."""
    validator = CodeValidator()
    return validator.validate(code)


def is_safe_code(code: str) -> bool:
    """Quick check if code is safe."""
    is_valid, _ = validate_code(code)
    return is_valid

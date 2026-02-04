"""
Algorithm API Router.

Endpoints:
- GET /list: List available algorithms
- POST /create: Create new algorithm
- GET /{name}: Get algorithm details
- DELETE /{name}: Delete algorithm
- POST /validate: Validate algorithm code
"""

import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class AlgorithmCreateRequest(BaseModel):
    name: str
    algorithm_type: str  # dispatch, relocation, multimodal
    code: str
    description: str = ""


class AlgorithmValidateRequest(BaseModel):
    code: str


@router.get("/list")
async def list_algorithms(algorithm_type: str = "all"):
    """List all available algorithms."""
    try:
        from dtumos.mcp.server import _list_algorithms

        result = await _list_algorithms({"algorithm_type": algorithm_type})
        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/create")
async def create_algorithm(request: AlgorithmCreateRequest):
    """Create and register a new algorithm."""
    try:
        from dtumos.mcp.server import _create_algorithm

        result = await _create_algorithm({
            "name": request.name,
            "algorithm_type": request.algorithm_type,
            "code": request.code,
            "description": request.description,
        })

        return json.loads(result[0].text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{name}")
async def get_algorithm(name: str, algorithm_type: str = "dispatch"):
    """Get algorithm details."""
    try:
        from dtumos.agentic.registry import AlgorithmRegistry

        info = AlgorithmRegistry.get_info(algorithm_type, name)
        if not info:
            raise HTTPException(status_code=404, detail=f"Algorithm not found: {name}")

        return info

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed. Install with: pip install dtumos[agentic]"
        )
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Algorithm not found: {name}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{name}")
async def delete_algorithm(name: str, algorithm_type: str = "dispatch"):
    """Delete a registered algorithm."""
    try:
        from dtumos.agentic.registry import AlgorithmRegistry

        success = AlgorithmRegistry.unregister(algorithm_type, name)
        if not success:
            raise HTTPException(status_code=404, detail=f"Algorithm not found: {name}")

        return {"status": "deleted", "name": name}

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/validate")
async def validate_algorithm(request: AlgorithmValidateRequest):
    """Validate algorithm code without registering."""
    try:
        from dtumos.agentic.validator import CodeValidator

        validator = CodeValidator()
        result = validator.validate_detailed(request.code)

        return {
            "valid": result.is_valid,
            "errors": result.errors,
            "warnings": result.warnings,
            "class_name": result.class_name,
            "base_classes": result.base_classes,
        }

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate")
async def generate_algorithm(
    objective: str,
    algorithm_type: str = "dispatch",
    constraints: Optional[List[str]] = None,
    name: Optional[str] = None,
):
    """Generate algorithm from specification."""
    try:
        from dtumos.agentic.generator import AlgorithmGenerator

        generator = AlgorithmGenerator()
        result = await generator.generate(
            algorithm_type=algorithm_type,
            objective=objective,
            constraints=constraints or [],
            name=name,
        )

        return {
            "success": result.success,
            "algorithm_name": result.algorithm_name,
            "algorithm_type": result.algorithm_type,
            "code": result.code if result.success else None,
            "error": result.error,
            "warnings": result.warnings,
        }

    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="Agentic module not installed"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

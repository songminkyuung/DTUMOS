"""
Algorithm Templates for DTUMOS Agentic AI System.

Templates provide code skeletons for LLM-based algorithm generation.
Each template includes:
- Class structure with proper inheritance
- Required method signatures
- Documentation placeholders
- Type hints

Usage:
    from dtumos.agentic.templates import get_template, DISPATCH_TEMPLATE

    # Get template by type
    template = get_template("dispatch")

    # Format with custom values
    code = template.format(
        class_name="MyDispatcher",
        objective="minimize pickup time",
        constraints="max pickup time 10 minutes",
        dispatch_code="...",
    )
"""

from dtumos.agentic.templates.dispatch import DISPATCH_TEMPLATE, DISPATCH_SIMPLE_TEMPLATE
from dtumos.agentic.templates.relocation import RELOCATION_TEMPLATE, RELOCATION_SIMPLE_TEMPLATE
from dtumos.agentic.templates.multimodal import MULTIMODAL_TEMPLATE, MULTIMODAL_SIMPLE_TEMPLATE


TEMPLATES = {
    "dispatch": DISPATCH_TEMPLATE,
    "dispatch_simple": DISPATCH_SIMPLE_TEMPLATE,
    "relocation": RELOCATION_TEMPLATE,
    "relocation_simple": RELOCATION_SIMPLE_TEMPLATE,
    "multimodal": MULTIMODAL_TEMPLATE,
    "multimodal_simple": MULTIMODAL_SIMPLE_TEMPLATE,
}


def get_template(template_type: str, simple: bool = False) -> str:
    """
    Get algorithm template by type.

    Args:
        template_type: "dispatch", "relocation", or "multimodal"
        simple: If True, return simplified template

    Returns:
        Template string with placeholders
    """
    key = f"{template_type}_simple" if simple else template_type
    if key not in TEMPLATES:
        raise ValueError(f"Unknown template type: {template_type}")
    return TEMPLATES[key]


def list_templates() -> list:
    """List available template names."""
    return list(TEMPLATES.keys())


__all__ = [
    "DISPATCH_TEMPLATE",
    "DISPATCH_SIMPLE_TEMPLATE",
    "RELOCATION_TEMPLATE",
    "RELOCATION_SIMPLE_TEMPLATE",
    "MULTIMODAL_TEMPLATE",
    "MULTIMODAL_SIMPLE_TEMPLATE",
    "TEMPLATES",
    "get_template",
    "list_templates",
]

"""
Mermaid code validation and post-processing utilities
Ensures Mermaid diagrams are syntactically valid before rendering
"""

import re
import logging
from typing import Tuple, Optional

logger = logging.getLogger(__name__)


def extract_mermaid_code(response: str) -> str:
    """
    Extract Mermaid code from LLM response, handling markdown wrapping.
    
    Args:
        response: LLM response that may contain Mermaid wrapped in markdown
        
    Returns:
        Clean Mermaid diagram code
        
    Raises:
        ValueError: If no valid Mermaid code found
    """
    # Try direct response first (should be just Mermaid code)
    if response.strip().startswith("flowchart") or response.strip().startswith("graph"):
        code = response.strip()
    else:
        # Try extracting from markdown code blocks
        patterns = [
            r'```mermaid\s*(.*?)\s*```',      # ```mermaid ... ```
            r'```\s*(flowchart.*?)\s*```',    # ``` flowchart ... ```
            r'```\s*(graph.*?)\s*```',        # ``` graph ... ```
        ]
        
        code = None
        for pattern in patterns:
            match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
            if match:
                code = match.group(1).strip()
                if code.startswith("flowchart") or code.startswith("graph"):
                    break
        
        if not code:
            raise ValueError(
                "Could not extract valid Mermaid code from response. "
                "Response should start with 'flowchart' or 'graph' or be wrapped in ```mermaid ... ```"
            )
    
    return code


def validate_mermaid_syntax(code: str) -> Tuple[bool, Optional[str]]:
    """
    Perform basic Mermaid syntax validation.
    
    Args:
        code: Mermaid code to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    checks = [
        # Check for common syntax issues
        ("Unmatched quotes", r'(?<![\\])"(?:[^"\\]|\\.)*?(?<![\\])"', code),
        ("Invalid node syntax", r'\[+.*?\]+', code),
        ("Invalid edge syntax", r'(-->|===|-.->|<-->)', code),
    ]
    
    # Basic checks - just verify basic structure exists
    if not code or len(code.strip()) < 10:
        return False, "Mermaid code is empty or too short"
    
    if "flowchart" not in code.lower() and "graph" not in code.lower():
        return False, "Diagram must start with 'flowchart' or 'graph' declaration"
    
    # Check for at least one node or edge definition
    if not re.search(r'[a-zA-Z0-9_]+\s*[\[\(]', code) and not re.search(r'-->', code):
        return False, "No nodes or edges found in diagram"
    
    return True, None


def sanitize_mermaid_code(code: str) -> str:
    """
    Clean and sanitize Mermaid code to prevent common errors.
    
    Args:
        code: Raw Mermaid code from LLM
        
    Returns:
        Sanitized Mermaid code
    """
    # Remove markdown backticks if present
    code = code.replace("```mermaid", "").replace("```", "").strip()
    
    # Remove any leading/trailing whitespace on each line
    lines = [line.rstrip() for line in code.split('\n')]
    code = '\n'.join(lines)
    
    # Remove empty lines at start and end
    code = code.strip()
    
    # Ensure proper line endings
    if not code.endswith('\n'):
        code += '\n'
    
    return code


def validate_and_clean_mermaid(code: str) -> Tuple[str, bool]:
    """
    Main validation and cleaning function.
    
    Args:
        code: Mermaid code to validate and clean
        
    Returns:
        Tuple of (cleaned_code, is_valid)
    """
    try:
        # Extract if wrapped
        code = extract_mermaid_code(code)
        
        # Sanitize
        code = sanitize_mermaid_code(code)
        
        # Validate
        is_valid, error = validate_mermaid_syntax(code)
        
        if not is_valid:
            logger.warning(f"Mermaid validation failed: {error}")
            return code, False
        
        logger.info(f"Mermaid code validated successfully ({len(code)} characters)")
        return code, True
        
    except Exception as e:
        logger.error(f"Error during Mermaid validation: {e}")
        return code, False

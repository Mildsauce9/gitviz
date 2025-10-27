"""
GitViz Package Root - Central Export Hub

This module re-exports all backend modules to provide a unified import interface.
Files from the backend/ folder can be imported directly without the 'backend.' prefix.

Usage:
    Instead of:
        from backend.core.database import _db
        from backend.utils.logger import logger
        from backend.llm.client import GeminiClient
    
    You can now use:
        from core.database import _db
        from utils.logger import logger
        from llm.client import GeminiClient

This allows seamless imports whether running from the root directory or from scripts
in subdirectories, avoiding import path issues when moving files around.
"""

# Re-export backend packages to root level
from backend.agents import *
from backend.api import *
from backend.core import *
from backend.llm import *
from backend.repositories import *
from backend.routes import *
from backend.services import *
from backend.tools import *
from backend.utils import *

__all__ = [
    "agents",
    "api",
    "core",
    "llm",
    "repositories",
    "routes",
    "services",
    "tools",
    "utils",
]

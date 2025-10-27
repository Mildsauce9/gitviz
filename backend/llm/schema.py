"""Schema definitions for LLM requests and responses"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class FunctionCall(BaseModel):
    """Schema for function calls extracted from code"""
    name: str
    parameters: List[str] = Field(default_factory=list)
    returns: Optional[str] = None


class CodeAnalysisResponse(BaseModel):
    """Schema for code analysis response from LLM"""
    functions: List[Dict[str, Any]] = Field(default_factory=list)
    classes: List[Dict[str, Any]] = Field(default_factory=list)
    dependencies: Dict[str, List[str]] = Field(default_factory=dict)
    summary: str = ""


class RepositoryAnalysisRequest(BaseModel):
    """Schema for repository analysis request"""
    repository_url: str
    entry_points: List[str] = Field(default_factory=list)
    language_filters: List[str] = Field(default_factory=lambda: ["py", "js", "ts", "java", "go"])


class RepositoryMetadata(BaseModel):
    """Schema for repository metadata"""
    url: str
    total_files: int
    languages_detected: List[str]
    entry_points: List[str]

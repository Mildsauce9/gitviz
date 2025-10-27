"""Pydantic models for API requests/responses and MongoDB data structures"""
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


# ============================================================
# Enums
# ============================================================

class AnalysisStatus(str, Enum):
    """Status of repository analysis"""
    PENDING = "pending"
    ANALYZING = "analyzing"
    COMPLETE = "complete"
    FAILED = "failed"


# ============================================================
# Base Models (for API responses)
# ============================================================

class FileMetadata(BaseModel):
    """Represents a single file in parsed metadata"""
    path: str
    type: str  # "module", "script", etc.
    size_bytes: int
    dependencies: List[Dict[str, Any]] = []
    functions: List[Dict[str, Any]] = []
    classes: List[Dict[str, Any]] = []
    imports: List[Dict[str, Any]] = []


class ParsedMetadataResponse(BaseModel):
    """Response model for parsed metadata"""
    id: str = Field(alias="_id")
    repository_id: str
    version: str
    created_at: datetime
    updated_at: datetime
    files: List[FileMetadata]
    call_graph: Dict[str, Any]
    execution_flows: List[Dict[str, Any]]
    total_files: int
    
    class Config:
        populate_by_name = True


class AnalysisResponse(BaseModel):
    """Response model for analysis"""
    id: str = Field(alias="_id")
    repository_id: str
    created_at: datetime
    updated_at: datetime
    version: str
    analysis_output: Dict[str, Any]
    mermaid_diagram: Optional[str] = None
    # Track B enrichments
    semantic_enrichment: Optional[Dict[str, Any]] = None
    code_smell_analysis: Optional[Dict[str, Any]] = None
    final_summary: Optional[Dict[str, Any]] = None
    
    class Config:
        populate_by_name = True


class RepositoryMetadata(BaseModel):
    """Repository metadata"""
    url: str
    name: str
    entry_points: List[str]
    total_files: int
    description: Optional[str] = None
    language: Optional[str] = None


class RepositoryResponse(BaseModel):
    """Response model for repository"""
    id: str = Field(alias="_id")
    owner: str
    name: str
    github_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    last_analyzed_at: Optional[datetime] = None
    status: AnalysisStatus
    parsed_metadata_id: Optional[str] = None
    analysis_id: Optional[str] = None
    
    class Config:
        populate_by_name = True


# ============================================================
# Request Models
# ============================================================

class AnalyzeRepositoryRequest(BaseModel):
    """Request to analyze a repository"""
    owner: str
    name: str
    entry_points: Optional[List[str]] = ["main.py", "app.py", "index.py", "index.js"]
    github_url: Optional[str] = None


class UpdateMermaidDiagramRequest(BaseModel):
    """Request to update mermaid diagram"""
    mermaid_code: str


# ============================================================
# Database Models (MongoDB documents as Pydantic models)
# ============================================================

class RepositoryDB(BaseModel):
    """MongoDB Repository document"""
    owner: str
    name: str
    github_url: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_analyzed_at: Optional[datetime] = None
    status: AnalysisStatus = AnalysisStatus.PENDING
    parsed_metadata_id: Optional[str] = None
    analysis_id: Optional[str] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class FileMetadataDB(BaseModel):
    """File metadata as stored in database"""
    path: str
    type: str
    size_bytes: int
    dependencies: List[Dict[str, Any]] = []
    functions: List[Dict[str, Any]] = []
    classes: List[Dict[str, Any]] = []
    imports: List[Dict[str, Any]] = []


class ParsedMetadataDB(BaseModel):
    """MongoDB ParsedMetadata document"""
    repository_id: str
    version: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    files: List[FileMetadataDB]
    call_graph: Dict[str, Any]
    execution_flows: List[Dict[str, Any]]
    repository_info: RepositoryMetadata


class AnalysisDB(BaseModel):
    """MongoDB Analysis document"""
    repository_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    version: str
    analysis_output: Dict[str, Any]
    mermaid_diagram: Optional[str] = None
    # Track B enrichments
    semantic_enrichment: Optional[Dict[str, Any]] = None
    code_smell_analysis: Optional[Dict[str, Any]] = None
    final_summary: Optional[Dict[str, Any]] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

"""Analysis API routes"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from motor.motor_asyncio import AsyncIOMotorDatabase
from core.database import get_database
from core.models import AnalysisResponse, UpdateMermaidDiagramRequest
from repositories.analysis_repository import AnalysisRepository
from services.analysis_service import AnalysisService
from utils.logger import logger

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


async def get_analysis_service(db: AsyncIOMotorDatabase = Depends(get_database)) -> AnalysisService:
    """Dependency to get AnalysisService"""
    repo = AnalysisRepository(db)
    return AnalysisService(repo)


@router.get("/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(
    analysis_id: str,
    service: AnalysisService = Depends(get_analysis_service)
):
    """Get analysis by ID"""
    try:
        logger.info(f"Fetching analysis: {analysis_id}")
        
        analysis = await service.get_by_id(analysis_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis {analysis_id} not found"
            )
        
        return AnalysisResponse(**analysis)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}", response_model=AnalysisResponse)
async def get_analysis_by_repository(
    repository_id: str,
    service: AnalysisService = Depends(get_analysis_service)
):
    """Get latest analysis for a repository"""
    try:
        logger.info(f"Fetching analysis for repository: {repository_id}")
        
        analysis = await service.get_analysis(repository_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis for repository {repository_id} not found"
            )
        
        return AnalysisResponse(**analysis)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/history", response_model=List[AnalysisResponse])
async def get_analysis_history(
    repository_id: str,
    limit: int = Query(5, ge=1, le=50),
    service: AnalysisService = Depends(get_analysis_service)
):
    """Get analysis history for a repository"""
    try:
        logger.info(f"Fetching analysis history for repository: {repository_id}")
        
        history = await service.get_analysis_history(repository_id, limit)
        
        return [AnalysisResponse(**analysis) for analysis in history]
        
    except Exception as e:
        logger.error(f"Error fetching analysis history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/diagram")
async def get_analysis_with_diagram(
    repository_id: str,
    service: AnalysisService = Depends(get_analysis_service)
):
    """Get analysis with Mermaid diagram for a repository"""
    try:
        logger.info(f"Fetching analysis with diagram for repository: {repository_id}")
        
        analysis = await service.get_analysis_with_diagram(repository_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis with diagram for repository {repository_id} not found"
            )
        
        return {
            "id": str(analysis.get("_id")),
            "mermaid_code": analysis.get("mermaid_diagram"),  # Changed from mermaid_diagram to mermaid_code
            "mermaid_diagram": analysis.get("mermaid_diagram"),  # Keep both for compatibility
            "analysis_output": analysis.get("analysis_output")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching analysis with diagram: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{analysis_id}/diagram")
async def update_mermaid_diagram(
    analysis_id: str,
    request: UpdateMermaidDiagramRequest,
    service: AnalysisService = Depends(get_analysis_service)
):
    """Update Mermaid diagram for an analysis"""
    try:
        logger.info(f"Updating Mermaid diagram for analysis: {analysis_id}")
        
        success = await service.update_mermaid_diagram(analysis_id, request.mermaid_code)
        
        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis {analysis_id} not found"
            )
        
        return {
            "status": "success",
            "message": f"Updated Mermaid diagram for analysis {analysis_id}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating Mermaid diagram: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/summary")
async def get_architecture_summary(
    repository_id: str,
    service: AnalysisService = Depends(get_analysis_service)
):
    """Get architecture summary for a repository"""
    try:
        logger.info(f"Fetching architecture summary for repository: {repository_id}")
        
        analysis = await service.get_analysis(repository_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis for repository {repository_id} not found"
            )
        
        return analysis.get("analysis_output", {})
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching architecture summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/final-summary")
async def get_final_summary(
    repository_id: str,
    service: AnalysisService = Depends(get_analysis_service)
):
    """
    Get final Track B summary for a repository
    Includes semantic enrichment, code smell analysis, and final summary
    """
    try:
        logger.info(f"Fetching final summary (Track B) for repository: {repository_id}")
        
        analysis = await service.get_analysis(repository_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis for repository {repository_id} not found"
            )
        
        # Return the Track B final summary if available, otherwise return a placeholder
        final_summary = analysis.get("final_summary")
        
        if not final_summary:
            # If Track B hasn't been run yet, return base analysis
            return {
                "status": "track_b_not_run",
                "message": "Track B analysis (semantic enrichment, code smell, summary) has not been executed yet",
                "analysis_output": analysis.get("analysis_output", {})
            }
        
        return {
            "status": "complete",
            "final_summary": final_summary,
            "semantic_enrichment": analysis.get("semantic_enrichment"),
            "code_smell_analysis": analysis.get("code_smell_analysis"),
            "analysis_output": analysis.get("analysis_output", {})
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching final summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))

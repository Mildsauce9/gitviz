"""Parsed Metadata API routes"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from motor.motor_asyncio import AsyncIOMotorDatabase
from core.database import get_database
from core.models import ParsedMetadataResponse
from repositories.parsed_metadata_repository import ParsedMetadataRepository
from services.parsed_metadata_service import ParsedMetadataService
from utils.logger import logger
from bson import ObjectId

router = APIRouter(prefix="/api/parsed_metadata", tags=["parsed_metadata"])


async def get_parsed_metadata_service(
    db: AsyncIOMotorDatabase = Depends(get_database)
) -> ParsedMetadataService:
    """Dependency to get ParsedMetadataService"""
    repo = ParsedMetadataRepository(db)
    return ParsedMetadataService(repo)


@router.get("/{metadata_id}", response_model=ParsedMetadataResponse)
async def get_parsed_metadata(
    metadata_id: str,
    service: ParsedMetadataService = Depends(get_parsed_metadata_service)
):
    """Get parsed metadata by ID"""
    try:
        logger.info(f"Fetching parsed metadata: {metadata_id}")
        
        metadata = await service.get_by_id(metadata_id)
        
        if not metadata:
            raise HTTPException(
                status_code=404,
                detail=f"Parsed metadata {metadata_id} not found"
            )
        
        return ParsedMetadataResponse(**metadata)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching parsed metadata: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}", response_model=ParsedMetadataResponse)
async def get_parsed_metadata_by_repository(
    repository_id: str,
    service: ParsedMetadataService = Depends(get_parsed_metadata_service)
):
    """Get latest parsed metadata for a repository"""
    try:
        logger.info(f"Fetching parsed metadata for repository: {repository_id}")
        
        metadata = await service.get_parsed_metadata(repository_id)
        
        if not metadata:
            raise HTTPException(
                status_code=404,
                detail=f"Parsed metadata for repository {repository_id} not found"
            )
        
        return ParsedMetadataResponse(**metadata)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching parsed metadata: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/history", response_model=List[ParsedMetadataResponse])
async def get_parsed_metadata_history(
    repository_id: str,
    limit: int = Query(5, ge=1, le=50),
    service: ParsedMetadataService = Depends(get_parsed_metadata_service)
):
    """Get parsed metadata history for a repository"""
    try:
        logger.info(f"Fetching parsed metadata history for repository: {repository_id}")
        
        history = await service.get_parsed_metadata_history(repository_id, limit)
        
        return [ParsedMetadataResponse(**metadata) for metadata in history]
        
    except Exception as e:
        logger.error(f"Error fetching parsed metadata history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/repository/{repository_id}/statistics")
async def get_parsed_metadata_statistics(
    repository_id: str,
    service: ParsedMetadataService = Depends(get_parsed_metadata_service)
):
    """Get statistics for parsed metadata"""
    try:
        logger.info(f"Fetching statistics for repository: {repository_id}")
        
        file_count = await service.get_file_count(repository_id)
        function_count = await service.get_function_count(repository_id)
        class_count = await service.get_class_count(repository_id)
        import_count = await service.get_import_count(repository_id)
        
        return {
            "repository_id": repository_id,
            "total_files": file_count,
            "total_functions": function_count,
            "total_classes": class_count,
            "total_imports": import_count
        }
        
    except Exception as e:
        logger.error(f"Error fetching statistics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

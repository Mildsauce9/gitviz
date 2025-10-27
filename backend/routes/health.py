"""Health check and API info routes"""
from fastapi import APIRouter, HTTPException
from utils.logger import logger

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "gitviz-backend",
        "version": "1.0.0"
    }


@router.get("/info", tags=["health"])
async def api_info():
    """API information endpoint"""
    return {
        "name": "GitViz Backend API",
        "version": "1.0.0",
        "description": "GitHub repository visualization and analysis API",
        "endpoints": {
            "repositories": "/api/repositories",
            "analysis": "/api/analysis",
            "parsed_metadata": "/api/parsed_metadata",
            "health": "/api/health"
        }
    }

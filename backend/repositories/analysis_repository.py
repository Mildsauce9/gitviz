"""Repository for Analysis collection - inherits from BaseRepository"""
from typing import Optional, Dict, Any, List
from motor.motor_asyncio import AsyncIOMotorDatabase
from repositories.base_repository import BaseRepository
from utils.logger import logger


class AnalysisRepository(BaseRepository):
    """Repository for accessing Analysis documents"""

    def __init__(self, database: AsyncIOMotorDatabase):
        """Initialize repository"""
        super().__init__(database, "analysis")
    
    async def get_by_repository_id(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest analysis for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Analysis document or None if not found
        """
        try:
            analysis = await self.collection.find_one(
                {"repository_id": repository_id},
                sort=[("created_at", -1)]
            )
            return analysis
        except Exception as e:
            logger.error(f"Error fetching analysis for repository {repository_id}: {e}")
            raise
    
    async def get_history_by_repository_id(
        self, 
        repository_id: str, 
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get analysis history for a repository
        
        Args:
            repository_id: Repository ID
            limit: Maximum number of records to return
            
        Returns:
            List of Analysis documents
        """
        try:
            cursor = (
                self.collection
                .find({"repository_id": repository_id})
                .sort("created_at", -1)
                .limit(limit)
            )
            history = await cursor.to_list(length=limit)
            return history
        except Exception as e:
            logger.error(f"Error fetching analysis history for {repository_id}: {e}")
            raise
    
    async def get_with_mermaid(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest analysis with mermaid diagram for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Analysis document with mermaid or None if not found
        """
        try:
            analysis = await self.collection.find_one(
                {
                    "repository_id": repository_id,
                    "mermaid_diagram": {"$ne": None}
                },
                sort=[("created_at", -1)]
            )
            return analysis
        except Exception as e:
            logger.error(f"Error fetching analysis with mermaid for {repository_id}: {e}")
            raise
    
    async def update_mermaid(self, analysis_id: str, mermaid_code: str) -> bool:
        """
        Update mermaid diagram for an analysis
        
        Args:
            analysis_id: Analysis ID
            mermaid_code: Mermaid diagram code
            
        Returns:
            True if updated, False if not found
        """
        try:
            return await self.update(analysis_id, {"mermaid_diagram": mermaid_code})
        except Exception as e:
            logger.error(f"Error updating mermaid diagram for analysis {analysis_id}: {e}")
            raise

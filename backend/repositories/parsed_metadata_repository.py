"""Repository for ParsedMetadata collection - inherits from BaseRepository"""
from typing import Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from repositories.base_repository import BaseRepository
from utils.logger import logger


class ParsedMetadataRepository(BaseRepository):
    """Repository for accessing ParsedMetadata documents"""
    
    def __init__(self, database: AsyncIOMotorDatabase):
        """Initialize repository"""
        super().__init__(database, "parsed_metadata")
    
    async def get_by_repository_id(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get parsed metadata by repository ID (most recent)
        
        Args:
            repository_id: Repository ID
            
        Returns:
            ParsedMetadata document or None if not found
        """
        try:
            metadata = await self.find_one({"repository_id": repository_id})
            return metadata
        except Exception as e:
            logger.error(f"Error fetching parsed metadata for repository {repository_id}: {e}")
            raise
    
    async def get_history_by_repository_id(
        self, 
        repository_id: str, 
        limit: int = 5
    ) -> list:
        """
        Get parse history for a repository (sorted by date)
        
        Args:
            repository_id: Repository ID
            limit: Maximum number of records to return
            
        Returns:
            List of ParsedMetadata documents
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
            logger.error(f"Error fetching parsed metadata history for {repository_id}: {e}")
            raise

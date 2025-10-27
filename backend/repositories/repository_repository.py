"""Repository for Repository collection - inherits from BaseRepository"""
from typing import Optional, List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from repositories.base_repository import BaseRepository
from utils.logger import logger


class RepositoryRepository(BaseRepository):
    """Repository for accessing Repository documents"""

    def __init__(self, database: AsyncIOMotorDatabase):
        """Initialize repository"""
        super().__init__(database, "repositories")
    
    async def get_by_owner_and_name(self, owner: str, name: str) -> Optional[Dict[str, Any]]:
        """
        Get repository by owner and name (most common operation)
        
        Args:
            owner: Repository owner
            name: Repository name
            
        Returns:
            Repository document or None if not found
        """
        try:
            repo = await self.find_one({"owner": owner, "name": name})
            return repo
        except Exception as e:
            logger.error(f"Error fetching repository {owner}/{name}: {e}")
            raise
    
    async def get_by_owner(self, owner: str, skip: int = 0, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get all repositories by owner
        
        Args:
            owner: Repository owner
            skip: Number of documents to skip
            limit: Maximum number of documents to return
            
        Returns:
            List of repositories
        """
        try:
            repos = await self.find({"owner": owner}, skip, limit)
            return repos
        except Exception as e:
            logger.error(f"Error fetching repositories for owner {owner}: {e}")
            raise
    
    async def get_recent_analyzed(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recently analyzed repositories
        
        Args:
            limit: Maximum number of repositories to return
            
        Returns:
            List of recently analyzed repositories
        """
        try:
            cursor = self.collection.find().sort("last_analyzed_at", -1).limit(limit)
            repos = await cursor.to_list(length=limit)
            return repos
        except Exception as e:
            logger.error(f"Error fetching recent repositories: {e}")
            raise

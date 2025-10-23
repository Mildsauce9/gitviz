"""Base service class with common business logic"""
from typing import Any, Dict, Optional, List
from motor.motor_asyncio import AsyncIOMotorDatabase
from utils.logger import logger


class BaseService:
    """Base service class for common business logic"""
    
    def __init__(self, repository):
        """
        Initialize service
        
        Args:
            repository: Repository instance for data access
        """
        self.repository = repository
    
    async def create(self, data: Dict[str, Any]) -> str:
        """
        Create a new item
        
        Args:
            data: Item data
            
        Returns:
            ID of created item
        """
        try:
            item_id = await self.repository.create(data)
            logger.info(f"Created item: {item_id}")
            return item_id
        except Exception as e:
            logger.error(f"Error creating item: {e}")
            raise
    
    async def get_by_id(self, item_id: str) -> Optional[Dict[str, Any]]:
        """
        Get item by ID
        
        Args:
            item_id: Item ID
            
        Returns:
            Item data or None if not found
        """
        try:
            item = await self.repository.get_by_id(item_id)
            return item
        except Exception as e:
            logger.error(f"Error fetching item {item_id}: {e}")
            raise
    
    async def get_all(self, skip: int = 0, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get all items with pagination
        
        Args:
            skip: Number of items to skip
            limit: Maximum number of items to return
            
        Returns:
            List of items
        """
        try:
            items = await self.repository.get_all(skip, limit)
            return items
        except Exception as e:
            logger.error(f"Error fetching items: {e}")
            raise
    
    async def update(self, item_id: str, data: Dict[str, Any]) -> bool:
        """
        Update an item
        
        Args:
            item_id: Item ID
            data: Data to update
            
        Returns:
            True if updated, False if not found
        """
        try:
            success = await self.repository.update(item_id, data)
            if success:
                logger.info(f"Updated item: {item_id}")
            return success
        except Exception as e:
            logger.error(f"Error updating item {item_id}: {e}")
            raise
    
    async def delete(self, item_id: str) -> bool:
        """
        Delete an item
        
        Args:
            item_id: Item ID
            
        Returns:
            True if deleted, False if not found
        """
        try:
            success = await self.repository.delete(item_id)
            if success:
                logger.info(f"Deleted item: {item_id}")
            return success
        except Exception as e:
            logger.error(f"Error deleting item {item_id}: {e}")
            raise

"""Base repository with common CRUD operations"""
from typing import Any, List, Optional, Dict
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from utils.logger import logger


class BaseRepository:
    """Base repository class with common CRUD operations"""

    def __init__(self, database: AsyncIOMotorDatabase, collection_name: str):
        """
        Initialize repository
        
        Args:
            database: AsyncDatabase instance from Motor
            collection_name: Name of the MongoDB collection
        """
        self.db = database
        self.collection_name = collection_name
        self.collection = database[collection_name]
    
    async def create(self, document: Dict[str, Any]) -> str:
        """
        Create a new document
        
        Args:
            document: Document data to insert
            
        Returns:
            ID of created document
        """
        try:
            result = await self.collection.insert_one(document)
            logger.debug(f"Created document in {self.collection_name}: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error creating document in {self.collection_name}: {e}")
            raise
    
    async def get_by_id(self, document_id: str) -> Optional[Dict[str, Any]]:
        """
        Get document by ID
        
        Args:
            document_id: Document ID
            
        Returns:
            Document or None if not found
        """
        try:
            document = await self.collection.find_one({"_id": ObjectId(document_id)})
            return document
        except Exception as e:
            logger.error(f"Error fetching document from {self.collection_name}: {e}")
            raise
    
    async def get_all(self, skip: int = 0, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get all documents with pagination
        
        Args:
            skip: Number of documents to skip
            limit: Maximum number of documents to return
            
        Returns:
            List of documents
        """
        try:
            cursor = self.collection.find().skip(skip).limit(limit)
            documents = await cursor.to_list(length=limit)
            return documents
        except Exception as e:
            logger.error(f"Error fetching documents from {self.collection_name}: {e}")
            raise
    
    async def update(self, document_id: str, update_data: Dict[str, Any]) -> bool:
        """
        Update a document
        
        Args:
            document_id: Document ID
            update_data: Data to update
            
        Returns:
            True if document was updated, False if not found
        """
        try:
            result = await self.collection.update_one(
                {"_id": ObjectId(document_id)},
                {"$set": update_data}
            )
            if result.modified_count == 0:
                logger.warning(f"Document not found in {self.collection_name}: {document_id}")
                return False
            logger.debug(f"Updated document in {self.collection_name}: {document_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating document in {self.collection_name}: {e}")
            raise
    
    async def delete(self, document_id: str) -> bool:
        """
        Delete a document
        
        Args:
            document_id: Document ID
            
        Returns:
            True if document was deleted, False if not found
        """
        try:
            result = await self.collection.delete_one({"_id": ObjectId(document_id)})
            if result.deleted_count == 0:
                logger.warning(f"Document not found in {self.collection_name}: {document_id}")
                return False
            logger.debug(f"Deleted document from {self.collection_name}: {document_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting document from {self.collection_name}: {e}")
            raise
    
    async def find(self, query: Dict[str, Any], skip: int = 0, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Find documents matching a query
        
        Args:
            query: MongoDB query filter
            skip: Number of documents to skip
            limit: Maximum number of documents to return
            
        Returns:
            List of matching documents
        """
        try:
            cursor = self.collection.find(query).skip(skip).limit(limit)
            documents = await cursor.to_list(length=limit)
            return documents
        except Exception as e:
            logger.error(f"Error finding documents in {self.collection_name}: {e}")
            raise
    
    async def find_one(self, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Find a single document matching a query
        
        Args:
            query: MongoDB query filter
            
        Returns:
            Document or None if not found
        """
        try:
            document = await self.collection.find_one(query)
            return document
        except Exception as e:
            logger.error(f"Error finding document in {self.collection_name}: {e}")
            raise
    
    async def count(self, query: Optional[Dict[str, Any]] = None) -> int:
        """
        Count documents matching a query
        
        Args:
            query: MongoDB query filter (optional)
            
        Returns:
            Number of matching documents
        """
        try:
            query = query or {}
            count = await self.collection.count_documents(query)
            return count
        except Exception as e:
            logger.error(f"Error counting documents in {self.collection_name}: {e}")
            raise
    
    async def exists(self, query: Dict[str, Any]) -> bool:
        """
        Check if document exists matching a query
        
        Args:
            query: MongoDB query filter
            
        Returns:
            True if document exists, False otherwise
        """
        try:
            document = await self.collection.find_one(query)
            return document is not None
        except Exception as e:
            logger.error(f"Error checking existence in {self.collection_name}: {e}")
            raise

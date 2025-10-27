"""Service for ParsedMetadata business logic"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from services.base_service import BaseService
from repositories.parsed_metadata_repository import ParsedMetadataRepository
from utils.logger import logger


class ParsedMetadataService(BaseService):
    """Service for parsed metadata business logic"""
    
    def __init__(self, repository: ParsedMetadataRepository):
        """Initialize service"""
        super().__init__(repository)
        self.repository: ParsedMetadataRepository = repository
    
    async def save_parsed_metadata(
        self, 
        repository_id: str,
        parsed_data: Dict[str, Any],
        repository_info: Dict[str, Any]
    ) -> str:
        """
        Save parsed metadata for a repository
        
        Args:
            repository_id: Repository ID
            parsed_data: Parsed metadata (files, call_graph, execution_flows)
            repository_info: Repository information
            
        Returns:
            ID of created ParsedMetadata document
        """
        try:
            metadata_doc = {
                "repository_id": repository_id,
                "version": "1.0",
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "files": parsed_data.get("files", []),
                "call_graph": parsed_data.get("call_graph", {}),
                "execution_flows": parsed_data.get("execution_flows", []),
                "repository_info": repository_info,
            }
            
            metadata_id = await self.repository.create(metadata_doc)
            logger.info(f"Saved parsed metadata for repository {repository_id}: {metadata_id}")
            return metadata_id
            
        except Exception as e:
            logger.error(f"Error saving parsed metadata: {e}")
            raise
    
    async def get_parsed_metadata(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest parsed metadata for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            ParsedMetadata document or None
        """
        try:
            metadata = await self.repository.get_by_repository_id(repository_id)
            return metadata
        except Exception as e:
            logger.error(f"Error fetching parsed metadata for {repository_id}: {e}")
            raise
    
    async def get_parsed_metadata_history(
        self, 
        repository_id: str, 
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get parse history for a repository
        
        Args:
            repository_id: Repository ID
            limit: Maximum number of records to return
            
        Returns:
            List of ParsedMetadata documents
        """
        try:
            history = await self.repository.get_history_by_repository_id(repository_id, limit)
            return history
        except Exception as e:
            logger.error(f"Error fetching parsed metadata history for {repository_id}: {e}")
            raise
    
    async def get_file_count(self, repository_id: str) -> int:
        """
        Get total file count for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Total number of files
        """
        try:
            metadata = await self.get_parsed_metadata(repository_id)
            if metadata:
                return len(metadata.get("files", []))
            return 0
        except Exception as e:
            logger.error(f"Error getting file count for {repository_id}: {e}")
            raise
    
    async def get_function_count(self, repository_id: str) -> int:
        """
        Get total function count for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Total number of functions
        """
        try:
            metadata = await self.get_parsed_metadata(repository_id)
            if metadata:
                total_functions = 0
                for file_info in metadata.get("files", []):
                    total_functions += len(file_info.get("functions", []))
                return total_functions
            return 0
        except Exception as e:
            logger.error(f"Error getting function count for {repository_id}: {e}")
            raise

    async def get_class_count(self, repository_id: str) -> int:
        """
        Get total class count for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Total number of classes
        """
        try:
            metadata = await self.get_parsed_metadata(repository_id)
            if metadata:
                total_classes = 0
                for file_info in metadata.get("files", []):
                    total_classes += len(file_info.get("classes", []))
                return total_classes
            return 0
        except Exception as e:
            logger.error(f"Error getting class count for {repository_id}: {e}")
            raise

    async def get_import_count(self, repository_id: str) -> int:
        """
        Get total import count for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Total number of imports/dependencies
        """
        try:
            metadata = await self.get_parsed_metadata(repository_id)
            if metadata:
                total_imports = 0
                for file_info in metadata.get("files", []):
                    total_imports += len(file_info.get("dependencies", []))
                return total_imports
            return 0
        except Exception as e:
            logger.error(f"Error getting import count for {repository_id}: {e}")
            raise

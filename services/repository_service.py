"""Service for Repository business logic"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from services.base_service import BaseService
from repositories.repository_repository import RepositoryRepository
from core.models import AnalysisStatus
from utils.logger import logger


class RepositoryService(BaseService):
    """Service for repository business logic"""
    
    def __init__(self, repository: RepositoryRepository):
        """Initialize service"""
        super().__init__(repository)
        self.repository: RepositoryRepository = repository
    
    async def get_or_create_repository(
        self, 
        owner: str, 
        name: str, 
        github_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get existing repository or create new one
        
        Args:
            owner: Repository owner
            name: Repository name
            github_url: GitHub URL (optional)
            
        Returns:
            Repository document
        """
        try:
            # Check if repository exists
            existing_repo = await self.repository.get_by_owner_and_name(owner, name)
            
            if existing_repo:
                logger.info(f"Repository found: {owner}/{name}")
                return existing_repo
            
            # Create new repository
            repo_data = {
                "owner": owner,
                "name": name,
                "github_url": github_url,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "last_analyzed_at": None,
                "status": AnalysisStatus.PENDING,
                "parsed_metadata_id": None,
                "analysis_id": None,
            }
            
            repo_id = await self.repository.create(repo_data)
            logger.info(f"Created new repository: {owner}/{name} with ID: {repo_id}")
            
            repo_data["_id"] = repo_id
            return repo_data
            
        except Exception as e:
            logger.error(f"Error in get_or_create_repository: {e}")
            raise
    
    async def get_repository_by_owner_and_name(
        self, 
        owner: str, 
        name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get repository by owner and name
        
        Args:
            owner: Repository owner
            name: Repository name
            
        Returns:
            Repository document or None
        """
        try:
            repo = await self.repository.get_by_owner_and_name(owner, name)
            return repo
        except Exception as e:
            logger.error(f"Error fetching repository {owner}/{name}: {e}")
            raise
    
    async def get_repositories_by_owner(
        self, 
        owner: str, 
        skip: int = 0, 
        limit: int = 10
    ) -> List[Dict[str, Any]]:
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
            repos = await self.repository.get_by_owner(owner, skip, limit)
            return repos
        except Exception as e:
            logger.error(f"Error fetching repositories for {owner}: {e}")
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
            repos = await self.repository.get_recent_analyzed(limit)
            return repos
        except Exception as e:
            logger.error(f"Error fetching recent repositories: {e}")
            raise
    
    async def update_analysis_status(
        self, 
        repository_id: str, 
        status: AnalysisStatus,
        parsed_metadata_id: Optional[str] = None,
        analysis_id: Optional[str] = None
    ) -> bool:
        """
        Update repository analysis status
        
        Args:
            repository_id: Repository ID
            status: New status
            parsed_metadata_id: Parsed metadata ID (optional)
            analysis_id: Analysis ID (optional)
            
        Returns:
            True if updated, False if not found
        """
        try:
            update_data = {
                "status": status,
                "updated_at": datetime.utcnow(),
            }
            
            if parsed_metadata_id:
                update_data["parsed_metadata_id"] = parsed_metadata_id
            
            if analysis_id:
                update_data["analysis_id"] = analysis_id
                update_data["last_analyzed_at"] = datetime.utcnow()
            
            success = await self.repository.update(repository_id, update_data)
            return success
        except Exception as e:
            logger.error(f"Error updating analysis status for {repository_id}: {e}")
            raise

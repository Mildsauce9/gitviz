"""Service for Analysis business logic"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from services.base_service import BaseService
from repositories.analysis_repository import AnalysisRepository
from utils.logger import logger


class AnalysisService(BaseService):
    """Service for analysis business logic"""
    
    def __init__(self, repository: AnalysisRepository):
        """Initialize service"""
        super().__init__(repository)
        self.repository: AnalysisRepository = repository
    
    async def save_analysis(
        self, 
        repository_id: str,
        analysis_output: Dict[str, Any],
        mermaid_diagram: Optional[str] = None,
        semantic_enrichment: Optional[Dict[str, Any]] = None,
        code_smell_analysis: Optional[Dict[str, Any]] = None,
        final_summary: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Save analysis for a repository
        
        Args:
            repository_id: Repository ID
            analysis_output: Analysis output from analyzer agent
            mermaid_diagram: Optional Mermaid diagram code (Track A)
            semantic_enrichment: Optional semantic analysis (Track B)
            code_smell_analysis: Optional code smell analysis (Track B)
            final_summary: Optional summary from summarizer agent (Track B)
            
        Returns:
            ID of created Analysis document
        """
        try:
            analysis_doc = {
                "repository_id": repository_id,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "version": "1.0",
                "analysis_output": analysis_output,
                "mermaid_diagram": mermaid_diagram,
                "semantic_enrichment": semantic_enrichment,
                "code_smell_analysis": code_smell_analysis,
                "final_summary": final_summary,
            }
            
            analysis_id = await self.repository.create(analysis_doc)
            logger.info(f"Saved analysis for repository {repository_id}: {analysis_id}")
            return analysis_id
            
        except Exception as e:
            logger.error(f"Error saving analysis: {e}")
            raise
    
    async def get_analysis(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest analysis for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Analysis document or None
        """
        try:
            analysis = await self.repository.get_by_repository_id(repository_id)
            return analysis
        except Exception as e:
            logger.error(f"Error fetching analysis for {repository_id}: {e}")
            raise
    
    async def get_analysis_history(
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
            history = await self.repository.get_history_by_repository_id(repository_id, limit)
            return history
        except Exception as e:
            logger.error(f"Error fetching analysis history for {repository_id}: {e}")
            raise
    
    async def get_analysis_with_diagram(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest analysis with Mermaid diagram
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Analysis document with mermaid diagram or None
        """
        try:
            analysis = await self.repository.get_with_mermaid(repository_id)
            return analysis
        except Exception as e:
            logger.error(f"Error fetching analysis with diagram for {repository_id}: {e}")
            raise
    
    async def update_mermaid_diagram(
        self, 
        analysis_id: str, 
        mermaid_code: str
    ) -> bool:
        """
        Update Mermaid diagram for an analysis
        
        Args:
            analysis_id: Analysis ID
            mermaid_code: Mermaid diagram code
            
        Returns:
            True if updated, False if not found
        """
        try:
            success = await self.repository.update_mermaid(analysis_id, mermaid_code)
            if success:
                logger.info(f"Updated Mermaid diagram for analysis {analysis_id}")
            return success
        except Exception as e:
            logger.error(f"Error updating Mermaid diagram for {analysis_id}: {e}")
            raise
    
    async def get_architecture_summary(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """
        Get architecture summary from analysis
        
        Args:
            analysis_id: Analysis ID
            
        Returns:
            Architecture summary or None
        """
        try:
            analysis = await self.repository.get_by_id(analysis_id)
            if analysis:
                return analysis.get("analysis_output", {})
            return None
        except Exception as e:
            logger.error(f"Error fetching architecture summary for {analysis_id}: {e}")
            raise
    
    async def update_track_b_enrichments(
        self,
        analysis_id: str,
        semantic_enrichment: Optional[Dict[str, Any]] = None,
        code_smell_analysis: Optional[Dict[str, Any]] = None,
        final_summary: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Update Track B enrichments for an analysis
        
        Args:
            analysis_id: Analysis ID
            semantic_enrichment: Optional semantic analysis to update
            code_smell_analysis: Optional code smell analysis to update
            final_summary: Optional summary to update
            
        Returns:
            True if updated, False if not found
        """
        try:
            update_doc = {"updated_at": datetime.utcnow()}
            
            if semantic_enrichment is not None:
                update_doc["semantic_enrichment"] = semantic_enrichment
            if code_smell_analysis is not None:
                update_doc["code_smell_analysis"] = code_smell_analysis
            if final_summary is not None:
                update_doc["final_summary"] = final_summary
            
            success = await self.repository.update(analysis_id, update_doc)
            if success:
                logger.info(f"Updated Track B enrichments for analysis {analysis_id}")
            return success
        except Exception as e:
            logger.error(f"Error updating Track B enrichments for {analysis_id}: {e}")
            raise
    
    async def get_final_summary(self, repository_id: str) -> Optional[Dict[str, Any]]:
        """
        Get final summary (Track B output) for a repository
        
        Args:
            repository_id: Repository ID
            
        Returns:
            Final summary or None
        """
        try:
            analysis = await self.repository.get_by_repository_id(repository_id)
            if analysis:
                return analysis.get("final_summary")
            return None
        except Exception as e:
            logger.error(f"Error fetching final summary for {repository_id}: {e}")
            raise

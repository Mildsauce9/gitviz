"""Semantic Purpose Agent: Adds human-readable descriptions to components

LLM-based agent that reads component names and function names from the 
deterministic analyzer output and generates semantic descriptions.
"""

import logging
import json
from typing import Dict, Any, Optional, List, Callable
import time

logger = logging.getLogger(__name__)


class SemanticPurposeAgent:
    """
    LLM agent for generating semantic descriptions of components and functions.
    
    Input: Component IDs, names, and function names from analysis_results.json
    Output: Enriched JSON with human-readable descriptions for each component
    """
    
    def __init__(self, llm_client):
        """Initialize with LLM client"""
        self.llm = llm_client
    
    async def analyze(
        self,
        analysis_results: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        Analyze files and their important nodes to add semantic descriptions.
        
        Args:
            analysis_results: Output from the filter layer with grouped structure.
            repo_name: Repository name.
            repo_owner: Repository owner.
            stream_callback: Optional async callable to stream LLM thinking/responses
            
        Returns:
            Enriched analysis with semantic descriptions for files and nodes.
        """
        start_time = time.time()
        logger.info("Starting semantic purpose analysis on grouped data.")
        
        try:
            analysis = analysis_results.get("analysis", {})
            files = analysis.get("files", [])
            
            if not files:
                logger.warning("No files to analyze in semantic purpose agent.")
                return analysis_results
            
            enriched_files = []
            
            for i, file_data in enumerate(files):
                logger.debug(f"Analyzing file {i+1}/{len(files)}: {file_data.get('name')}")
                
                # Generate a description for the file itself
                file_description = await self._generate_file_description(file_data, repo_name, stream_callback)
                file_data["semantic_description"] = file_description
                
                # Generate descriptions for each important node within the file
                enriched_nodes = []
                for node in file_data.get("nodes", []):
                    node_description = await self._generate_node_description(node, file_data['name'], repo_name, stream_callback)
                    node["semantic_description"] = node_description
                    enriched_nodes.append(node)
                
                file_data["nodes"] = enriched_nodes
                enriched_files.append(file_data)
            
            analysis["files"] = enriched_files
            
            elapsed = time.time() - start_time
            logger.info(f"Semantic analysis completed in {elapsed:.2f}s")
            
            return {
                **analysis_results,
                "analysis": analysis,
                "semantic_agent_metadata": {
                    "execution_time_seconds": elapsed,
                    "files_analyzed": len(enriched_files),
                },
            }
            
        except Exception as e:
            logger.error(f"Error during semantic analysis: {e}", exc_info=True)
            raise

    async def _generate_file_description(self, file_data: Dict[str, Any], repo_name: str, stream_callback: Optional[Callable] = None) -> str:
        """Generates a semantic description for a file based on its nodes."""
        file_name = file_data.get("name", "Unknown file")
        nodes = file_data.get("nodes", [])
        
        node_summaries = [
            f"- {node.get('name', 'Unnamed node')} ({node.get('type', 'unknown')})"
            for node in nodes
        ]
        
        prompt = f"""Based on the following file information from the repository '{repo_name}', generate a concise (1-2 sentence) description of this file's primary purpose.

File Path: {file_name}

It contains the following important functions/classes:
{chr(10).join(node_summaries)}

What is the main role of this file in the application?"""
        
        try:
            # Log tokens and prompt BEFORE LLM call
            token_est = self.llm._estimate_tokens(prompt) if hasattr(self.llm, '_estimate_tokens') else None
            logger.info(f"[Track B] [SemanticPurpose] File Description LLM Call")
            logger.info(f"[Track B] [SemanticPurpose] Tokens: {token_est}")
            logger.debug(f"[Track B] [SemanticPurpose] Prompt:\n{prompt[:500]}...")
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'token_estimate', 'agent': 'Semantic Purpose', 'tokens': token_est or 0})}\n\n"
                logger.debug(f"[Track B] [SemanticPurpose] Sending token_estimate SSE")
                await stream_callback(sse_msg)
            
            response = await self.llm.chat_completion(messages=[{"role": "user", "content": prompt}], stream_callback=stream_callback)
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'llm_response_chunk', 'agent': 'Semantic Purpose', 'text': response[:100]})}\n\n"
                logger.debug(f"[Track B] [SemanticPurpose] Sending llm_response_chunk SSE")
                await stream_callback(sse_msg)
            
            return response.strip().replace('"', '')
        except Exception as e:
            logger.warning(f"[Track B] [SemanticPurpose] LLM failed for file {file_name}, using fallback. Error: {e}")
            return f"This file, {file_name}, contains several important components related to the application's core logic."

    async def _generate_node_description(self, node_data: Dict[str, Any], file_path: str, repo_name: str, stream_callback: Optional[Callable] = None) -> str:
        """Generates a semantic description for a single node (function/class)."""
        node_name = node_data.get("name", "Unknown")
        node_type = node_data.get("type", "unknown")
        
        prompt = f"""In the repository '{repo_name}', inside the file '{file_path}', there is a {node_type} named '{node_name}'.

Given its name and type, what is its specific role or responsibility?

Provide a very concise (1 sentence) description."""
        
        try:
            # Log tokens and prompt BEFORE LLM call
            token_est = self.llm._estimate_tokens(prompt) if hasattr(self.llm, '_estimate_tokens') else None
            logger.info(f"[Track B] [SemanticPurpose] Node Description LLM Call")
            logger.info(f"[Track B] [SemanticPurpose] Tokens: {token_est}")
            logger.debug(f"[Track B] [SemanticPurpose] Prompt:\n{prompt}")
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'token_estimate', 'agent': 'Semantic Purpose', 'tokens': token_est or 0})}\n\n"
                logger.debug(f"[Track B] [SemanticPurpose] Sending token_estimate SSE for node {node_name}")
                await stream_callback(sse_msg)
            
            response = await self.llm.chat_completion(messages=[{"role": "user", "content": prompt}], stream_callback=stream_callback)
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'llm_response_chunk', 'agent': 'Semantic Purpose', 'text': response[:100]})}\n\n"
                logger.debug(f"[Track B] [SemanticPurpose] Sending llm_response_chunk SSE for node {node_name}")
                await stream_callback(sse_msg)
            
            return response.strip().replace('"', '')
        except Exception as e:
            logger.warning(f"[Track B] [SemanticPurpose] LLM failed for node {node_name}, using fallback. Error: {e}")
            return f"A {node_type} responsible for a specific piece of functionality within {file_path}."
    
    def _fallback_description(
        self,
        name: str,
        comp_type: str,
        function_count: int,
        class_count: int,
    ) -> str:
        """DEPRECATED: Fallback description generator."""
        return f"The {name} {comp_type} provides core functionality."

"""Code Smell & Risk Agent: Analyzes metrics for code quality issues

LLM-based agent that reads metrics (complexity, importance scores) from the 
deterministic analyzer and generates high-level insights about code quality and risks.
"""

import logging
import json
from typing import Dict, Any, Optional, List, Callable
import time

logger = logging.getLogger(__name__)


class CodeSmellRiskAgent:
    """
    LLM agent for analyzing code smells and architectural risks.
    
    Input: Metrics (complexity, importance scores, dependencies) from analysis_results.json
    Output: Enriched JSON with code smell warnings and risk assessments
    """
    
    def __init__(self, llm_client):
        """Initialize with LLM client"""
        self.llm = llm_client
    
    async def analyze(
        self,
        semantic_results: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        Analyze the grouped structure for code smells and architectural risks.
        
        Args:
            semantic_results: Enriched analysis from SemanticPurposeAgent.
            repo_name: Repository name.
            repo_owner: Repository owner.
            stream_callback: Optional async callable to stream LLM thinking/responses
            
        Returns:
            Further enriched analysis with risk insights.
        """
        start_time = time.time()
        logger.info("Starting code smell and risk analysis on grouped data.")
        
        try:
            analysis = semantic_results.get("analysis", {})
            files = analysis.get("files", [])
            links = analysis.get("links", [])
            
            # Assess risks for each important node within each file
            risk_assessment_count = 0
            for file_data in files:
                enriched_nodes = []
                for node in file_data.get("nodes", []):
                    risks = await self._assess_node_risks(node, file_data['name'], repo_name, stream_callback)
                    node.update({
                        "code_smells": risks.get("smells", []),
                        "risk_level": risks.get("risk_level", "low"),
                        "risk_insights": risks.get("insights", ""),
                    })
                    if risks.get("smells"):
                        risk_assessment_count += 1
                    enriched_nodes.append(node)
                file_data["nodes"] = enriched_nodes

            # Analyze global risks based on the overall structure
            global_risks = await self._analyze_global_risks(analysis, repo_name, stream_callback)
            
            elapsed = time.time() - start_time
            logger.info(f"Code smell analysis completed in {elapsed:.2f}s")
            
            return {
                **semantic_results,
                "analysis": analysis,
                "code_smell_agent_metadata": {
                    "execution_time_seconds": elapsed,
                    "nodes_analyzed": sum(len(f.get("nodes", [])) for f in files),
                    "nodes_with_risks": risk_assessment_count,
                    "global_risks": global_risks,
                },
            }
            
        except Exception as e:
            logger.error(f"Error during code smell analysis: {e}", exc_info=True)
            raise

    async def _assess_node_risks(self, node: Dict[str, Any], file_path: str, repo_name: str, stream_callback: Optional[Callable] = None) -> Dict[str, Any]:
        """Assess code smells and risks for a single node using an LLM."""
        complexity = node.get("complexity_score", 0)
        importance = node.get("importance_score", 0)
        in_cycle = node.get("in_cycle", False)
        
        detected_issues = []
        if complexity > 0.7:
            detected_issues.append("high_complexity")
        if importance > 0.8:
            detected_issues.append("critical_importance")
        if in_cycle:
            detected_issues.append("part_of_circular_dependency")

        context = f"""Analyze the following component from the repository '{repo_name}' for code smells and architectural risks.

File Path: {file_path}
Component Name: {node.get('name')}
Type: {node.get('type')}

Metrics:
- Complexity Score: {complexity:.2f} (0-1, higher is more complex)
- Importance Score: {importance:.2f} (0-1, higher is more central)
- Part of Circular Dependency: {in_cycle}

Based on these metrics, provide:
1. A JSON array of potential code smells (e.g., ["high_complexity", "god_object"]).
2. An overall risk level as a string ("low", "medium", "high", "critical").
3. A brief, 1-sentence explanation of the risks.

Format the entire response as a single JSON object with keys: "smells", "risk_level", "insights"."""

        try:
            # Log tokens and prompt BEFORE LLM call
            token_est = self.llm._estimate_tokens(context) if hasattr(self.llm, '_estimate_tokens') else None
            logger.info(f"[Track B] [CodeSmell] Risk Assessment LLM Call")
            logger.info(f"[Track B] [CodeSmell] Tokens: {token_est}")
            logger.debug(f"[Track B] [CodeSmell] Prompt:\n{context[:500]}...")
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'token_estimate', 'agent': 'Code Smell Risk', 'tokens': token_est or 0})}\n\n"
                logger.debug(f"[Track B] [CodeSmell] Sending token_estimate SSE")
                await stream_callback(sse_msg)
            
            response = await self.llm.chat_completion(messages=[{"role": "user", "content": context}], stream_callback=stream_callback)
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'llm_response_chunk', 'agent': 'Code Smell Risk', 'text': response[:100]})}\n\n"
                logger.debug(f"[Track B] [CodeSmell] Sending llm_response_chunk SSE")
                await stream_callback(sse_msg)
            
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start != -1 and json_end != 0:
                return json.loads(response[json_start:json_end])
            return self._fallback_risk_assessment(node)
        except Exception as e:
            logger.warning(f"[Track B] [CodeSmell] LLM risk assessment failed for {node.get('name')}: {e}")
            return self._fallback_risk_assessment(node)
    
    async def _analyze_global_risks(self, analysis: Dict[str, Any], repo_name: str, stream_callback: Optional[Callable] = None) -> Dict[str, Any]:
        """Analyze global architectural risks from the grouped structure."""
        circular_deps = analysis.get("circular_dependencies", [])
        metrics_summary = analysis.get("metrics_summary", {})
        
        global_issues = []
        if circular_deps:
            global_issues.append({
                "issue": "circular_dependencies",
                "count": len(circular_deps),
                "severity": "high",
            })
            
        # Additional global risk analysis can be added here
        
        return {
            "total_issues": len(global_issues),
            "issues": global_issues,
            "overall_risk": "high" if circular_deps else "medium",
        }
    
    def _fallback_risk_assessment(self, node: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a fallback risk assessment based on metrics when the LLM fails."""
        complexity = node.get("complexity_score", 0)
        in_cycle = node.get("in_cycle", False)
        smells = []
        risk_level = "low"
        
        if complexity > 0.8:
            smells.append("high_complexity")
            risk_level = "medium"
        if in_cycle:
            smells.append("circular_dependency")
            risk_level = "high"
            
        return {
            "smells": smells,
            "risk_level": risk_level,
            "insights": "Fallback assessment: High complexity or circular dependencies may be present.",
        }

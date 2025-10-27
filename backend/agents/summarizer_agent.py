"""Summarizer Agent: Generates final architecture overview and key insights

LLM-based agent that reads the complete enriched JSON from semantic and code smell 
agents and generates the final architecture_overview and key_insights fields.
"""

import logging
import json
from typing import Dict, Any, Optional, List, Callable
import time

logger = logging.getLogger(__name__)


class SummarizerAgent:
    """
    LLM agent for generating final architecture summaries and insights.
    
    Input: Complete enriched analysis_results.json from semantic + code smell agents
    Output: Enriched JSON with architecture_overview and key_insights fields
    """
    
    def __init__(self, llm_client):
        """Initialize with LLM client"""
        self.llm = llm_client
    
    async def analyze(
        self,
        risk_results: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        Generate final architecture overview and insights
        
        Args:
            risk_results: Output from CodeSmellRiskAgent
            repo_name: Repository name
            repo_owner: Repository owner
            stream_callback: Optional async callable to stream LLM thinking/responses
            
        Returns:
            Final enriched analysis with overview and insights
        """
        start_time = time.time()
        logger.info("Starting final summarization")
        
        try:
            analysis = risk_results.get("analysis", {})
            
            # Generate architecture overview
            logger.debug("Generating architecture overview")
            overview = await self._generate_architecture_overview(analysis, repo_name, repo_owner, stream_callback)
            
            # Generate key insights
            logger.debug("Extracting key insights")
            insights = await self._extract_key_insights(analysis)
            
            # Generate recommendations
            logger.debug("Generating recommendations")
            recommendations = await self._generate_recommendations(analysis)
            
            # Build final summary
            summary = {
                "architecture_overview": overview,
                "key_insights": insights,
                "recommendations": recommendations,
                "analysis_quality_score": self._calculate_quality_score(analysis),
            }
            
            elapsed = time.time() - start_time
            logger.info(f"Summarization completed in {elapsed:.2f}s")
            
            # Preserve existing summary fields if they exist, but overwrite with new ones
            existing_summary = analysis.get("summary", {})
            existing_summary.update(summary)

            return {
                **risk_results,
                "analysis": {
                    **analysis,
                    "summary": existing_summary,
                },
                "summarizer_agent_metadata": {
                    "execution_time_seconds": elapsed,
                },
            }
            
        except Exception as e:
            logger.error(f"Error during summarization: {e}", exc_info=True)
            raise
    
    async def _generate_architecture_overview(
        self,
        analysis: Dict[str, Any],
        repo_name: str,
        repo_owner: str,
        stream_callback: Optional[Callable] = None,
    ) -> str:
        """Generate executive summary of the architecture"""
        files = analysis.get("files", [])
        all_nodes = [node for file_data in files for node in file_data.get("nodes", [])]
        
        classification = analysis.get("primary_classification", "unknown")
        patterns = analysis.get("architecture_patterns", [])
        metrics = analysis.get("metrics_summary", {})
        
        # Create a summary of files and their top nodes
        file_summary_parts = []
        for file_data in files[:3]: # Limit to first 3 files for brevity
            file_name = file_data.get('name', 'Unknown File')
            file_desc = file_data.get('semantic_description', 'No description.')
            nodes_in_file = file_data.get('nodes', [])
            node_names = [n.get('name', 'Unnamed') for n in nodes_in_file[:2]]
            summary_line = f"  - File '{file_name}': {file_desc} (Contains: {', '.join(node_names)}{'...' if len(nodes_in_file) > 2 else ''})"
            file_summary_parts.append(summary_line)

        if len(files) > 3:
            file_summary_parts.append(f"  ... and {len(files) - 3} more files.")

        file_summary = "\n".join(file_summary_parts)

        context = f"""Generate a concise (3-5 sentences) executive summary of this repository's architecture:

Repository: {repo_owner}/{repo_name}
Architecture Type: {classification}
Total Files: {len(files)}
Total Components (Nodes): {len(all_nodes)}
Total Dependencies: {metrics.get('total_dependencies', 0)}
Graph Density: {metrics.get('graph_density', 0):.2f}
Detected Patterns: {', '.join(p.get('name', '') for p in patterns) if patterns else 'None'}
Components in Cycles: {metrics.get('components_in_cycles', 0)}

File & Component Summary:
{file_summary}

Generate a professional architecture overview that explains:
1. The overall structure and design approach, referencing the file-based organization.
2. Key architectural patterns identified.
3. Main architectural strengths.
4. Any areas of concern from the metrics.

Be technical but accessible."""

        try:
            # Log tokens and prompt BEFORE LLM call
            token_est = self.llm._estimate_tokens(context) if hasattr(self.llm, '_estimate_tokens') else None
            logger.info(f"[Track B] [Summarizer] Architecture Overview LLM Call")
            logger.info(f"[Track B] [Summarizer] Tokens: {token_est}")
            logger.debug(f"[Track B] [Summarizer] Prompt:\n{context[:500]}...")
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'token_estimate', 'agent': 'Summarizer', 'tokens': token_est or 0})}\n\n"
                logger.debug(f"[Track B] [Summarizer] Sending token_estimate SSE")
                await stream_callback(sse_msg)
            
            response = await self.llm.chat_completion(
                messages=[{"role": "user", "content": context}],
                stream_callback=stream_callback
            )
            
            if stream_callback:
                sse_msg = f"data: {json.dumps({'status': 'llm_response_chunk', 'agent': 'Summarizer', 'text': response[:100]})}\n\n"
                logger.debug(f"[Track B] [Summarizer] Sending llm_response_chunk SSE")
                await stream_callback(sse_msg)
            
            return response.strip()
        except Exception as e:
            logger.warning(f"[Track B] [Summarizer] Error generating overview: {e}")
            return self._fallback_overview(repo_name, classification, len(all_nodes))
    
    async def _extract_key_insights(
        self,
        analysis: Dict[str, Any],
    ) -> List[str]:
        """Extract key architectural insights"""
        insights = []
        
        files = analysis.get("files", [])
        all_nodes = [node for file_data in files for node in file_data.get("nodes", [])]
        circular_deps = analysis.get("circular_dependencies", [])
        patterns = analysis.get("architecture_patterns", [])
        metrics = analysis.get("metrics_summary", {})
        
        # Insight 1: Most important components
        sorted_nodes = sorted(
            all_nodes,
            key=lambda x: x.get("importance_score", 0),
            reverse=True
        )
        
        if sorted_nodes:
            top_node = sorted_nodes[0]
            insights.append(
                f"The '{top_node.get('name')}' component is the most critical dependency "
                f"in the system (importance score: {top_node.get('importance_score', 0):.2f})"
            )
        
        # Insight 2: Circular dependencies
        if circular_deps:
            insights.append(
                f"Found {len(circular_deps)} circular dependency chains that could impact maintainability"
            )
        
        # Insight 3: Architecture patterns
        if patterns:
            pattern_names = [p.get("name", "") for p in patterns]
            insights.append(
                f"Architecture follows {', '.join(pattern_names)} patterns"
            )
        
        # Insight 4: High-risk components
        high_risk = [c for c in all_nodes if c.get("risk_level") == "high" or c.get("risk_level") == "critical"]
        if high_risk:
            insights.append(
                f"{len(high_risk)} components flagged as high-risk due to complexity or coupling issues"
            )
        
        # Insight 5: Overall cohesion
        graph_density = metrics.get("graph_density", 0)
        if graph_density > 0.5:
            insights.append("The system exhibits high coupling - components are tightly interdependent")
        else:
            insights.append("Good component separation - most components are loosely coupled")
        
        return insights[:5]  # Return top 5 insights
    
    async def _generate_recommendations(
        self,
        analysis: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Generate actionable recommendations"""
        recommendations = []
        
        files = analysis.get("files", [])
        all_nodes = [node for file_data in files for node in file_data.get("nodes", [])]
        circular_deps = analysis.get("circular_dependencies", [])
        
        # Recommendation 1: Address circular dependencies
        if circular_deps:
            affected_components = []
            for dep_chain in circular_deps[:2]:
                affected_components.append(", ".join(dep_chain[:3]))

            recommendations.append({
                "priority": "high",
                "category": "Architecture",
                "title": "Resolve Circular Dependencies",
                "description": f"Identified {len(circular_deps)} circular dependency chains. "
                    "Consider refactoring these components to create a cleaner dependency graph.",
                "affected_components": affected_components,
            })
        
        # Recommendation 2: Reduce complexity
        high_complexity = sorted(
            [c for c in all_nodes if c.get("complexity_score", 0) > 0.7],
            key=lambda x: x.get("complexity_score", 0),
            reverse=True
        )
        if high_complexity:
            recommendations.append({
                "priority": "high",
                "category": "Code Quality",
                "title": "Reduce Component Complexity",
                "description": f"{len(high_complexity)} components have high complexity scores. "
                    "Consider breaking them into smaller, single-responsibility components.",
                "affected_components": [c.get("name", "") for c in high_complexity[:3]],
            })
        
        # Recommendation 3: Decouple central hub
        hub_components = sorted(
            [
                c for c in all_nodes 
                if c.get("importance_score", 0) > 0.8 and c.get("depended_by_count", 0) > 10
            ],
            key=lambda x: x.get("importance_score", 0),
            reverse=True
        )
        if hub_components:
            recommendations.append({
                "priority": "medium",
                "category": "Architecture",
                "title": "Decouple Central Hubs",
                "description": f"Some components are heavily depended upon ({hub_components[0].get('depended_by_count', 0)}+ dependents). "
                    "Consider introducing interfaces or facades to reduce direct dependencies.",
                "affected_components": [c.get("name", "") for c in hub_components[:3]],
            })
        
        # Recommendation 4: Add more entry points/interfaces
        entry_points = analysis.get("entry_points", [])
        if len(entry_points) < 3:
            recommendations.append({
                "priority": "low",
                "category": "Architecture",
                "title": "Define More Entry Points",
                "description": "The system has few defined entry points. Consider creating more specific interfaces.",
                "affected_components": [],
            })
        
        return recommendations[:4]  # Return top 4 recommendations
    
    def _calculate_quality_score(self, analysis: Dict[str, Any]) -> float:
        """Calculate overall analysis quality score (0-1)"""
        score = 0.5  # Start with baseline
        
        metrics = analysis.get("metrics_summary", {})
        files = analysis.get("files", [])
        all_nodes = [node for file_data in files for node in file_data.get("nodes", [])]
        
        if not all_nodes:
            return 0.0

        # Deduct for circular dependencies
        if analysis.get("circular_dependencies"):
            score -= 0.1 * min(len(analysis.get("circular_dependencies", [])), 3)
        
        # Add for good separation
        if metrics.get("graph_density", 0) < 0.3:
            score += 0.1
        
        # Check for component descriptions
        described_components = sum(
            1 for c in all_nodes if c.get("semantic_description")
        )
        score += (described_components / len(all_nodes)) * 0.2
        
        # Cap at 1.0
        return min(max(score, 0), 1.0)
    
    def _fallback_overview(self, repo_name: str, classification: str, component_count: int) -> str:
        """Generate fallback overview when LLM fails"""
        return (
            f"The {repo_name} repository follows a {classification} architecture pattern with "
            f"{component_count} main components. The system is organized into distinct functional areas "
            f"with dependencies managed through component boundaries. The architecture appears suitable "
            f"for its scale and provides a reasonable foundation for the codebase."
        )

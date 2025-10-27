"""
AnalyzerAgent: LLM-powered architectural analysis of parsed repositories
Delegates all analysis to LLM using the ANALYZER_AGENT_PROMPT
"""

import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from llm.prompts import ANALYZER_AGENT_PROMPT

logger = logging.getLogger(__name__)


class AnalyzerAgent:
    """
    LLM-powered agent for architectural analysis of parsed repository metadata.
    Delegates all analysis logic to the LLM using the analyzer agent prompt.
    """
    
    def __init__(self, llm_client, output_dir: Optional[str] = None):
        """Initialize analyzer agent with LLM client"""
        self.llm = llm_client
        self.output_dir = Path(output_dir or "/Users/kailashr/Documents/Personal Projects/gitviz/output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def analyze(
        self, 
        parsed_metadata: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        Analyze parsed repository metadata using LLM with the analyzer agent prompt
        
        Args:
            parsed_metadata: Output from ParseAst.analyze_repository()
            repo_name: Repository name
            repo_owner: Repository owner
            stream_callback: Optional callback for streaming LLM responses
            
        Returns:
            Analysis output matching output_schema from prompt.json
        """
        try:
            logger.info(f"Starting LLM-based analysis for {repo_owner}/{repo_name}")
            
            if stream_callback:
                stream_callback("🧠 Analyzing repository structure...")
            
            # Extract basic info from parsed metadata
            files = parsed_metadata.get("files", [])
            total_files = len(files)
            primary_language = self._detect_primary_language(files)
            detected_frameworks = self._detect_frameworks(files)
            
            # Build file summary
            file_summary = self._build_file_summary(files)
            
            if stream_callback:
                stream_callback(f"  → Identified {total_files} files, primary language: {primary_language}")
                stream_callback(f"  → Detected frameworks: {', '.join(detected_frameworks) if detected_frameworks else 'None'}")
            
            # Prepare prompt with parsed metadata
            prompt = ANALYZER_AGENT_PROMPT.format(
                repo_name=repo_name,
                total_files=total_files,
                primary_language=primary_language,
                detected_frameworks=detected_frameworks,
                file_summary=file_summary,
                parsed_metadata=json.dumps(parsed_metadata, indent=2)[:5000]  # Limit size
            )
            
            if stream_callback:
                stream_callback("  → Sending to AI for deep analysis...")
            
            logger.debug(f"Sending analysis request to LLM for {repo_owner}/{repo_name}")
            
            # Create a wrapper callback for streaming
            llm_stream_callback = None
            if stream_callback:
                token_count = [0]
                def llm_callback(chunk):
                    token_count[0] += 1
                    if token_count[0] % 50 == 0:  # Update every 50 tokens
                        stream_callback(f"  → AI processing... ({token_count[0]} tokens generated)")
                llm_stream_callback = llm_callback
            
            # Call LLM with the analyzer prompt
            response = await self.llm.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                stream_callback=llm_stream_callback
            )
            
            if stream_callback:
                stream_callback("  → Parsing AI response...")
            
            # Parse LLM response as JSON (may be wrapped in markdown)
            try:
                output = self._extract_json_from_response(response)
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"LLM response was not valid JSON: {response[:500]}")
                # Create a fallback response instead of crashing
                logger.warning(f"Using fallback response due to JSON parse error: {e}")
                output = self._create_fallback_analysis(
                    repo_name=repo_name,
                    repo_owner=repo_owner,
                    files=files,
                    primary_language=primary_language,
                    detected_frameworks=detected_frameworks
                )
                if stream_callback:
                    stream_callback("  ⚠ Warning: LLM response parse error, using fallback analysis")
            
            logger.info(f"Analysis complete for {repo_owner}/{repo_name}")
            await self._save_analysis(repo_name, repo_owner, output)
            
            if stream_callback:
                stream_callback("  ✓ Analysis complete")
            
            return output
            
        except Exception as e:
            logger.error(f"Error analyzing repository: {e}", exc_info=True)
            if stream_callback:
                stream_callback(f"  ✗ Error: {str(e)}")
            raise
    
    def _create_fallback_analysis(self, repo_name: str, repo_owner: str, files: list, primary_language: str, detected_frameworks: list) -> Dict[str, Any]:
        """
        Create a fallback analysis when LLM response fails to parse
        Provides basic analysis structure to keep pipeline working
        """
        logger.info(f"Creating fallback analysis for {repo_owner}/{repo_name}")
        
        total_functions = sum(len(f.get("functions", [])) for f in files)
        total_classes = sum(len(f.get("classes", [])) for f in files)
        total_imports = sum(len(f.get("dependencies", [])) for f in files)
        
        return {
            "analysis_metadata": {
                "confidence": "low",
                "warnings": ["LLM response parsing failed, using automated analysis"],
                "method": "fallback"
            },
            "repository": {
                "name": repo_name,
                "owner": repo_owner,
                "type": "unknown",
                "type_confidence": 0.0,
                "primary_languages": [primary_language],
                "detected_frameworks": detected_frameworks,
                "purpose": "Repository analysis (LLM unavailable)",
                "architecture_pattern": "unknown"
            },
            "components": [],
            "component_file_mapping": {},
            "data_flows": [],
            "external_dependencies": [],
            "statistics": {
                "total_files": len(files),
                "total_functions": total_functions,
                "total_classes": total_classes,
                "total_imports": total_imports,
                "estimated_loc": sum(f.get("size_bytes", 0) // 40 for f in files)  # Rough estimate
            }
        }
    
    def _extract_json_from_response(self, response: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM response, handling markdown wrapping
        
        Args:
            response: LLM response that may contain JSON wrapped in markdown
            
        Returns:
            Parsed JSON dictionary
            
        Raises:
            json.JSONDecodeError: If no valid JSON found
        """
        # Try parsing as-is first
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Try extracting from markdown code blocks
        import re
        
        # Look for ```json ... ``` or ``` ... ``` patterns
        patterns = [
            r'```json\s*(.*?)\s*```',  # ```json ... ```
            r'```\s*(.*?)\s*```',       # ``` ... ```
        ]
        
        for pattern in patterns:
            match = re.search(pattern, response, re.DOTALL)
            if match:
                json_str = match.group(1).strip()
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    continue
        
        # If no markdown wrapping found, raise error
        raise json.JSONDecodeError(
            f"Could not extract valid JSON from response",
            response,
            0
        )
    
    def _detect_primary_language(self, files: Dict[str, Any]) -> str:
        """Detect primary programming language from files"""
        ext_counts = {}
        for file_meta in files:
            path = file_meta.get("path", "")
            ext = path.split(".")[-1] if "." in path else "unknown"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
        
        language_map = {
            "py": "Python",
            "js": "JavaScript",
            "ts": "TypeScript",
            "java": "Java",
            "go": "Go",
            "rb": "Ruby",
            "php": "PHP"
        }
        
        most_common_ext = max(ext_counts, key=ext_counts.get) if ext_counts else "unknown"
        return language_map.get(most_common_ext, most_common_ext.capitalize())
    
    def _detect_frameworks(self, files: Dict[str, Any]) -> list:
        """Detect frameworks from file dependencies"""
        frameworks = set()
        framework_keywords = {
            "flask": "Flask",
            "django": "Django",
            "fastapi": "FastAPI",
            "react": "React",
            "vue": "Vue.js",
            "angular": "Angular",
            "tensorflow": "TensorFlow",
            "pytorch": "PyTorch",
            "pandas": "Pandas",
            "openai": "OpenAI"
        }
        
        for file_meta in files:
            for dep in file_meta.get("dependencies", []):
                dep_name = dep.get("name", "").lower() if isinstance(dep, dict) else str(dep).lower()
                for keyword, framework in framework_keywords.items():
                    if keyword in dep_name:
                        frameworks.add(framework)
        
        return list(frameworks)
    
    def _build_file_summary(self, files: Dict[str, Any]) -> str:
        """Build a summary of files for the LLM"""
        summary_lines = []
        for i, file_meta in enumerate(files[:10]):  # Limit to first 10 files
            path = file_meta.get("path", "unknown")
            func_count = len(file_meta.get("functions", []))
            class_count = len(file_meta.get("classes", []))
            summary_lines.append(f"  - {path}: {func_count} functions, {class_count} classes")
        
        return "\n".join(summary_lines)
    
    async def _save_analysis(self, repo_name: str, repo_owner: str, output: Dict) -> Path:
        """
        Save analysis output to file in current folder structure
        
        Args:
            repo_name: Repository name
            repo_owner: Repository owner
            output: Analysis output dictionary
            
        Returns:
            Path to saved analysis file
        """
        # Create repo folder structure: output/owner_repo/current/
        repo_dir = self.output_dir / f"{repo_owner}_{repo_name}"
        current_dir = repo_dir / "current"
        current_dir.mkdir(parents=True, exist_ok=True)
        
        # Also create events folder (empty for now)
        events_dir = repo_dir / "events"
        events_dir.mkdir(parents=True, exist_ok=True)
        
        # Save analysis.json
        analysis_file = current_dir / "analysis.json"
        with open(analysis_file, "w") as f:
            json.dump(output, f, indent=2)
        
        # Save metadata
        metadata = {
            "repository": repo_name,
            "owner": repo_owner,
            "last_updated": datetime.now().isoformat(),
            "event_count": 0
        }
        
        metadata_file = current_dir / "metadata.json"
        with open(metadata_file, "w") as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Analysis saved to {analysis_file}")
        logger.info(f"Repository structure created at {repo_dir}")
        
        return analysis_file

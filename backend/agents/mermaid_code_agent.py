"""
MermaidCodeAgent: LLM-powered Mermaid diagram generation for architecture visualization
Delegates all diagram generation to LLM using the MERMAID_AGENT_PROMPT
"""

import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from llm.prompts import MERMAID_AGENT_PROMPT
from llm.mermaid_validator import validate_and_clean_mermaid
from llm.mermaid_fixer import MermaidSyntaxFixer
from utils.debug_logger import (
    log_llm_request, log_llm_response, log_mermaid_code, 
    log_error, log_validation_result
)

logger = logging.getLogger(__name__)


class MermaidCodeAgent:
    """
    LLM-powered agent for generating Mermaid.js diagrams from architecture analysis.
    Delegates all diagram generation logic to the LLM using the mermaid agent prompt.
    """
    
    def __init__(self, llm_client, output_dir: Optional[str] = None):
        """Initialize mermaid agent with LLM client"""
        self.llm = llm_client
        self.output_dir = Path(output_dir or "/Users/kailashr/Documents/Personal Projects/gitviz/output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def generate_diagram(
        self, 
        analysis_output: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[callable] = None
    ) -> str:
        """
        Generate Mermaid diagram from architecture analysis using LLM
        
        Args:
            analysis_output: Output from AnalyzerAgent.analyze()
            repo_name: Repository name
            repo_owner: Repository owner
            stream_callback: Optional callback for streaming updates
            
        Returns:
            Mermaid diagram code as string
        """
        try:
            logger.info(f"[Track A] [Mermaid] Starting diagram generation for {repo_owner}/{repo_name}")
            
            if stream_callback:
                stream_callback("🎨 Generating Mermaid diagram...")
            
            # Prepare prompt with analysis JSON
            # Use string replacement instead of .format() to avoid conflicts with JSON braces in prompt
            prompt = MERMAID_AGENT_PROMPT.replace(
                "{analysis_json}",
                json.dumps(analysis_output, indent=2)
            )
            
            # Log tokens and prompt BEFORE LLM call
            token_est = self.llm._estimate_tokens(prompt) if hasattr(self.llm, '_estimate_tokens') else None
            logger.info(f"[Track A] [Mermaid] Diagram Generation LLM Call")
            logger.info(f"[Track A] [Mermaid] Tokens: {token_est}")
            logger.debug(f"[Track A] [Mermaid] Prompt (first 500 chars):\n{prompt[:500]}...")
            
            # Log prompt for debugging
            log_llm_request("diagram_generation", prompt, f"{repo_owner}_{repo_name}")
            
            if stream_callback:
                stream_callback("  → Sending architecture to AI for visualization...")
            
            logger.debug(f"[Track A] [Mermaid] Sending diagram generation request to LLM for {repo_owner}/{repo_name}")
            
            # Create a wrapper callback for streaming
            llm_stream_callback = None
            if stream_callback:
                token_count = [0]
                def llm_callback(chunk):
                    token_count[0] += 1
                    if token_count[0] % 30 == 0:  # Update every 30 tokens
                        stream_callback(f"  → AI generating diagram... ({token_count[0]} tokens)")
                llm_stream_callback = llm_callback
            
            # Call LLM with the mermaid prompt
            response = await self.llm.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                stream_callback=llm_stream_callback
            )
            
            # Log response for debugging
            log_llm_response("diagram_generation", response, f"{repo_owner}_{repo_name}")
            
            if stream_callback:
                stream_callback("  → Extracting Mermaid code...")
            
            # Extract Mermaid code from response (may be wrapped in markdown)
            try:
                mermaid_code = self._extract_mermaid_from_response(response)
                log_mermaid_code(mermaid_code, "diagram_generation", f"{repo_owner}_{repo_name}", is_fixed=False)
            except ValueError as e:
                logger.error(f"[Track A] [Mermaid] Could not extract Mermaid code from response: {response[:200]}")
                log_error(str(e), "diagram_extraction", f"{repo_owner}_{repo_name}", e)
                raise ValueError(f"Could not extract Mermaid code from response: {e}")
            
            if stream_callback:
                stream_callback("  → Applying syntax fixes...")
            
            # Apply syntax fixes to handle common LLM errors
            mermaid_code_fixed = MermaidSyntaxFixer.fix_common_syntax_errors(mermaid_code)
            log_mermaid_code(mermaid_code_fixed, "diagram_generation", f"{repo_owner}_{repo_name}", is_fixed=True)
            
            if stream_callback:
                stream_callback("  → Validating Mermaid syntax...")
            
            # Validate and clean Mermaid code
            mermaid_code_final, is_valid = validate_and_clean_mermaid(mermaid_code_fixed)
            log_validation_result(is_valid, "", mermaid_code_final, "diagram_generation", f"{repo_owner}_{repo_name}")
            
            if not is_valid:
                logger.warning(f"[Track A] [Mermaid] Diagram code validation failed, but proceeding with best effort")
                if stream_callback:
                    stream_callback(f"  ⚠️ Diagram may have syntax issues, attempting to render...")
            else:
                if stream_callback:
                    stream_callback(f"  ✅ Mermaid syntax validated")
            
            mermaid_code = mermaid_code_final
            
            logger.info(f"[Track A] [Mermaid] Diagram generation complete for {repo_owner}/{repo_name}")
            
            if stream_callback:
                stream_callback(f"  ✓ Generated diagram ({len(mermaid_code)} characters)")
            
            return mermaid_code
            
        except Exception as e:
            logger.error(f"Error generating Mermaid diagram: {e}", exc_info=True)
            if stream_callback:
                stream_callback(f"  ✗ Error: {str(e)}")
            raise
    
    def _extract_mermaid_from_response(self, response: str) -> str:
        """
        Extract Mermaid code from LLM response, handling markdown wrapping
        
        Args:
            response: LLM response that may contain Mermaid wrapped in markdown
            
        Returns:
            Mermaid diagram code
            
        Raises:
            ValueError: If no valid Mermaid code found
        """
        import re
        
        # Try direct response first (should be just Mermaid code)
        if response.strip().startswith("flowchart"):
            return response.strip()
        
        # Try extracting from markdown code blocks
        patterns = [
            r'```mermaid\s*(.*?)\s*```',  # ```mermaid ... ```
            r'```\s*(flowchart.*?)\s*```',  # ``` flowchart ... ```
            r'flowchart\s+(?:TD|LR).*',     # Direct flowchart without backticks
        ]
        
        for pattern in patterns:
            match = re.search(pattern, response, re.DOTALL)
            if match:
                code = match.group(1).strip() if match.lastindex and match.lastindex >= 1 else match.group(0).strip()
                if code.startswith("flowchart") or code.startswith("graph"):
                    return code
        
        # If no mermaid code found, raise error
        raise ValueError(
            f"Could not extract valid Mermaid code from response. "
            f"Response should start with 'flowchart' or be wrapped in ```mermaid ... ```"
        )
    
    async def save_diagram(
        self,
        mermaid_code: str,
        repo_name: str,
        repo_owner: str = "unknown",
        output_dir: Optional[Path] = None
    ) -> Path:
        """
        Save Mermaid diagram to file
        
        Args:
            mermaid_code: Mermaid diagram code
            repo_name: Repository name
            repo_owner: Repository owner
            output_dir: Optional custom output directory
            
        Returns:
            Path to saved diagram file
        """
        if output_dir is None:
            output_dir = self.output_dir / f"{repo_owner}_{repo_name}" / "current"
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        diagram_file = output_dir / "mermaid_diagram.mmd"
        
        try:
            with open(diagram_file, "w") as f:
                f.write(mermaid_code)
            
            logger.info(f"Mermaid diagram saved to {diagram_file}")
            return diagram_file
            
        except Exception as e:
            logger.error(f"Error saving Mermaid diagram: {e}", exc_info=True)
            raise

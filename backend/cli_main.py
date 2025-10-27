"""CLI integration using the new service layer

This module shows how to use the new services from the command line,
keeping the same workflow as the original main.py but using the database backend.
"""
import asyncio
import sys
import argparse
from pathlib import Path
from datetime import datetime
import json

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.database import _db
from core.models import AnalysisStatus
from repositories.repository_repository import RepositoryRepository
from repositories.parsed_metadata_repository import ParsedMetadataRepository
from repositories.analysis_repository import AnalysisRepository
from services.repository_service import RepositoryService
from services.parsed_metadata_service import ParsedMetadataService
from services.analysis_service import AnalysisService
from utils.config import Config
from utils.logger import logger
from utils.parser import save_json, format_metadata_for_display
from llm.client import GeminiClient
from tools import GitHubReader, LanguageDetector, ParseAst
from agents.analyzer_agent import AnalyzerAgent
from agents.mermaid_code_agent import MermaidCodeAgent


async def get_services():
    """Initialize and return all services"""
    db = _db.get_db()
    
    repo_repo = RepositoryRepository(db)
    metadata_repo = ParsedMetadataRepository(db)
    analysis_repo = AnalysisRepository(db)
    
    repo_service = RepositoryService(repo_repo)
    metadata_service = ParsedMetadataService(metadata_repo)
    analysis_service = AnalysisService(analysis_repo)
    
    return repo_service, metadata_service, analysis_service


async def main_with_db(repo_url: str, entry_points: list = None, output_file: str = None):
    """
    Main orchestration function using database backend
    
    Workflow:
    1. Connect to database
    2. Get or create repository in database
    3. Check if analysis exists in database
    4. If not, perform full analysis pipeline
    5. Save results to database
    """
    try:
        logger.info("Starting GitViz Repository Analysis with Database Backend")
        logger.info(f"Target Repository: {repo_url}")
        
        # Validate configuration
        Config.validate()
        logger.info("Configuration validated")
        
        # Connect to database
        await _db.connect()
        logger.info("Connected to MongoDB database")
        
        # Extract repo info
        repo_name = repo_url.split('/')[-1] if '/' in repo_url else repo_url
        repo_owner = repo_url.split('/')[0] if '/' in repo_url else 'unknown'
        
        logger.info(f"Repository: {repo_owner}/{repo_name}")
        
        # Get services
        repo_service, metadata_service, analysis_service = await get_services()
        
        # Get or create repository
        logger.info("Getting or creating repository in database...")
        repo = await repo_service.get_or_create_repository(repo_owner, repo_name)
        repo_id = str(repo.get("_id"))
        logger.info(f"Repository ID: {repo_id}")
        
        # Check for existing analysis
        logger.info("Checking for existing analysis...")
        existing_analysis = await analysis_service.get_analysis(repo_id)
        
        if existing_analysis:
            logger.info("✓ Analysis found in database cache")
            analysis_result = existing_analysis.get("analysis_output")
            mermaid_code = existing_analysis.get("mermaid_diagram")
            
            # Check for parsed metadata
            parsed_metadata = await metadata_service.get_parsed_metadata(repo_id)
            
            if parsed_metadata:
                print_results(mermaid_code, parsed_metadata)
                return analysis_result
        
        # No existing analysis, perform full pipeline
        logger.info("✗ No cached analysis found - starting fresh analysis pipeline")
        
        # Update status to analyzing
        await repo_service.update_analysis_status(repo_id, AnalysisStatus.ANALYZING)
        
        # Initialize LLM client
        llm_client = GeminiClient(api_key=Config.GEMINI_API_KEY)
        logger.info("Gemini LLM client initialized")
        
        # Parse repository
        logger.info("Step 1: Parsing repository...")
        github_reader = GitHubReader(access_token=Config.GITHUB_TOKEN)
        language_detector = LanguageDetector()
        
        tools = {
            'github_reader': github_reader,
            'language_detector': language_detector
        }
        parser = ParseAst(llm_client, tools)
        
        parsed_metadata = await parser.analyze_repository(
            repo_url=repo_url,
            entry_points=entry_points
        )
        logger.info("✓ Parsing completed")
        
        # Save parsed metadata to database
        logger.info("Saving parsed metadata to database...")
        repo_info = parsed_metadata.get("repository", {})
        parsed_id = await metadata_service.save_parsed_metadata(
            repository_id=repo_id,
            parsed_data=parsed_metadata,
            repository_info=repo_info
        )
        logger.info(f"✓ Parsed metadata saved: {parsed_id}")
        
        # Perform analysis
        logger.info("Step 2: Performing architectural analysis...")
        analyzer = AnalyzerAgent(llm_client, output_dir="./output")
        analysis_result = await analyzer.analyze(
            parsed_metadata=parsed_metadata,
            repo_name=repo_name,
            repo_owner=repo_owner
        )
        logger.info("✓ Analysis completed")
        
        # Generate Mermaid diagram
        logger.info("Step 3: Generating Mermaid diagram...")
        mermaid_agent = MermaidCodeAgent(llm_client, output_dir="./output")
        mermaid_code = await mermaid_agent.generate_diagram(
            analysis_output=analysis_result,
            repo_name=repo_name,
            repo_owner=repo_owner
        )
        logger.info("✓ Mermaid diagram generated")
        
        # Save analysis to database
        logger.info("Saving analysis to database...")
        analysis_id = await analysis_service.save_analysis(
            repository_id=repo_id,
            analysis_output=analysis_result,
            mermaid_diagram=mermaid_code
        )
        logger.info(f"✓ Analysis saved: {analysis_id}")
        
        # Update repository status
        await repo_service.update_analysis_status(
            repo_id,
            AnalysisStatus.COMPLETE,
            parsed_metadata_id=parsed_id,
            analysis_id=analysis_id
        )
        
        # Save to files for backward compatibility
        logger.info("Saving results to files for backward compatibility...")
        save_files(repo_owner, repo_name, parsed_metadata, analysis_result, mermaid_code)
        
        # Print results
        print_results(mermaid_code, parsed_metadata)
        
        return analysis_result
        
    except Exception as e:
        logger.error(f"Error during analysis: {e}", exc_info=True)
        raise
    finally:
        await _db.disconnect()
        logger.info("Disconnected from database")


def save_files(owner: str, name: str, parsed_metadata: dict, analysis_result: dict, mermaid_code: str):
    """Save results to files for backward compatibility"""
    output_dir = Path("./output")
    repo_dir = output_dir / f"{owner}_{name}"
    current_dir = repo_dir / "current"
    
    current_dir.mkdir(parents=True, exist_ok=True)
    
    # Save parsed metadata
    with open(current_dir / "parsed_metadata.json", "w") as f:
        json.dump(parsed_metadata, f, indent=2)
    
    # Save analysis
    with open(current_dir / "analysis.json", "w") as f:
        json.dump(analysis_result, f, indent=2)
    
    # Save mermaid diagram
    with open(current_dir / "mermaid_diagram.mmd", "w") as f:
        f.write(mermaid_code)
    
    logger.info(f"Files saved to {current_dir}")


def print_results(mermaid_code: str, parsed_metadata: dict):
    """Print analysis results"""
    print("\n" + "="*60)
    print("GENERATED MERMAID DIAGRAM")
    print("="*60)
    print(mermaid_code)
    print("="*60 + "\n")
    
    print("Detailed Analysis:")
    print(f"Total Files Analyzed: {len(parsed_metadata.get('files', []))}")
    print(f"Total Functions: {len(parsed_metadata.get('call_graph', []))}")
    print(f"Execution Flows Traced: {len(parsed_metadata.get('execution_flows', []))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="GitViz - GitHub Repository Visualization Tool (Database Backend)"
    )
    parser.add_argument(
        "repository",
        help="GitHub repository (e.g., 'owner/repo')"
    )
    parser.add_argument(
        "--entry-points",
        nargs="+",
        default=["main.py", "app.py", "index.py", "index.js"],
        help="Entry point files to analyze"
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Output file path for JSON results"
    )
    
    args = parser.parse_args()
    
    if not args.repository:
        parser.print_help()
        sys.exit(1)
    
    asyncio.run(main_with_db(
        repo_url=args.repository,
        entry_points=args.entry_points,
        output_file=args.output
    ))

"""Main orchestration script with intelligent caching workflow"""
import asyncio
import sys
import argparse
from pathlib import Path
import json

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.config import Config
from utils.logger import logger
from utils.parser import save_json, format_metadata_for_display
from llm.client import GeminiClient
from tools import GitHubReader, LanguageDetector, ParseAst
from agents.analyzer_agent import DeterministicAnalyzerAgent

from agents.mermaid_code_agent import MermaidCodeAgent

OUTPUT_DIR = Path("./output")


def check_existing_files(repo_owner: str, repo_name: str) -> dict:
    """
    Check which output files already exist for a repository
    
    Args:
        repo_owner: Repository owner
        repo_name: Repository name
        
    Returns:
        Dictionary with status of each file:
        {
            'repo_dir': Path,
            'current_dir': Path,
            'has_mermaid': bool,
            'has_analysis': bool,
            'has_parsed': bool,
            'mermaid_path': Path or None,
            'analysis_path': Path or None,
            'parsed_path': Path or None
        }
    """
    repo_dir = OUTPUT_DIR / f"{repo_owner}_{repo_name}"
    current_dir = repo_dir / "current"
    
    mermaid_path = current_dir / "mermaid_diagram.mmd"
    analysis_path = current_dir / "analysis.json"
    parsed_path = current_dir / "parsed_metadata.json"
    
    return {
        'repo_dir': repo_dir,
        'current_dir': current_dir,
        'has_mermaid': mermaid_path.exists(),
        'has_analysis': analysis_path.exists(),
        'has_parsed': parsed_path.exists(),
        'mermaid_path': mermaid_path if mermaid_path.exists() else None,
        'analysis_path': analysis_path if analysis_path.exists() else None,
        'parsed_path': parsed_path if parsed_path.exists() else None
    }


def load_json_file(file_path: Path) -> dict:
    """Load and parse JSON file"""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"Error loading {file_path}: {e}")
        return None


def load_mermaid_file(file_path: Path) -> str:
    """Load Mermaid diagram code from file"""
    try:
        with open(file_path, 'r') as f:
            return f.read()
    except IOError as e:
        logger.error(f"Error loading {file_path}: {e}")
        return None
    
async def main(repo_url: str, entry_points: list = None, output_file: str = None):
    """
    Main orchestration function with intelligent caching workflow.
    
    Workflow:
    1. Connect to repository
    2. Check if mermaid diagram exists → Load and display
    3. Else, check if analysis exists → Load it
    4. Else, check if parsed metadata exists → Load it
    5. Else, parse the codebase from scratch
    
    Args:
        repo_url: GitHub repository URL or owner/repo
        entry_points: List of entry point files
        output_file: Path to save output JSON
    """
    try:
        logger.info("Starting GitViz Repository Analysis")
        logger.info(f"Target Repository: {repo_url}")
        
        # Validate configuration
        Config.validate()
        logger.info("Configuration validated")
        
        # Extract repo info
        repo_name = repo_url.split('/')[-1] if '/' in repo_url else repo_url
        repo_owner = repo_url.split('/')[0] if '/' in repo_url else 'unknown'
        
        logger.info(f"Repository: {repo_owner}/{repo_name}")
        
        # Check existing files
        logger.info("Checking for existing cached files...")
        file_status = check_existing_files(repo_owner, repo_name)
        
        logger.info(f"  Mermaid diagram exists: {file_status['has_mermaid']}")
        logger.info(f"  Analysis exists: {file_status['has_analysis']}")
        logger.info(f"  Parsed metadata exists: {file_status['has_parsed']}")
        
        # Initialize LLM client (needed for all paths)
        llm_client = GeminiClient(api_key=Config.GEMINI_API_KEY)
        logger.info("Gemini LLM client initialized")
        
        # ============================================================
        # LEVEL 1: Check if Mermaid diagram already exists
        # ============================================================
        if file_status['has_mermaid']:
            logger.info("✓ Mermaid diagram found in cache")
            mermaid_code = load_mermaid_file(file_status['mermaid_path'])
            if mermaid_code:
                print("\n" + "="*60)
                print("CACHED MERMAID DIAGRAM FOUND")
                print("="*60)
                print(mermaid_code)
                print("="*60 + "\n")
                logger.info("✓ Workflow complete: Using cached Mermaid diagram")
                return {"status": "cached_mermaid", "path": str(file_status['mermaid_path'])}
        
        # ============================================================
        # LEVEL 2: Check if Analysis exists (no mermaid)
        # ============================================================
        analysis_result = None
        if file_status['has_analysis']:
            logger.info("✓ Analysis found in cache")
            analysis_result = load_json_file(file_status['analysis_path'])
        
        # ============================================================
        # LEVEL 3: Check if Parsed metadata exists (no analysis)
        # ============================================================
        parsed_metadata = None
        if analysis_result is None and file_status['has_parsed']:
            logger.info("✓ Parsed metadata found in cache")
            parsed_metadata = load_json_file(file_status['parsed_path'])
        
        # ============================================================
        # LEVEL 4: Parse codebase (no parsed metadata)
        # ============================================================
        if parsed_metadata is None:
            logger.info("✗ No cached parsed metadata found - starting fresh parse")
            
            # Initialize tools
            github_reader = GitHubReader(access_token=Config.GITHUB_TOKEN)
            language_detector = LanguageDetector()
            
            # Initialize parser tool
            tools = {
                'github_reader': github_reader,
                'language_detector': language_detector
            }
            parser = ParseAst(llm_client, tools)
            logger.info("AST parser tool initialized")
            
            # Step 1: Connect repository (already done above)
            logger.info("Step 1: Connected to repository")
            
            # Step 2: Convert files to AST
            logger.info("Step 2: Analyzing repository and extracting AST...")
            parsed_metadata = await parser.analyze_repository(
                repo_url=repo_url,
                entry_points=entry_points
            )
            logger.info("✓ AST extraction completed")
            
            # Step 3: Clean with deterministic parser
            logger.info("Step 3: Cleaning parsed output with deterministic parser...")
            # (Parser already does this in analyze_repository)
            logger.info("✓ Deterministic parsing completed")
            
            # Step 4: Store parsed metadata
            logger.info("Step 4: Storing parsed metadata...")
            current_dir = file_status['current_dir']
            current_dir.mkdir(parents=True, exist_ok=True)
            
            parsed_path = current_dir / "parsed_metadata.json"
            with open(parsed_path, 'w') as f:
                json.dump(parsed_metadata, f, indent=2)
            logger.info(f"✓ Parsed metadata saved to {parsed_path}")
        
        # ============================================================
        # If we have parsed metadata but no analysis, generate analysis
        # ============================================================
        if analysis_result is None:
            logger.info("Step 5: Generating architectural analysis...")
            
            # Initialize analyzer agent
            analyzer = DeterministicAnalyzerAgent(output_dir=str(OUTPUT_DIR))
            logger.info("Analyzer agent initialized")
            
            # Perform architectural analysis
            analysis_result = await analyzer.analyze(
                parsed_metadata=parsed_metadata,
                repo_name=repo_name,
                repo_owner=repo_owner
            )
            logger.info("✓ Architectural analysis completed")
            logger.info(f"✓ Analysis saved to {file_status['current_dir']}/analysis.json")
        else:
            logger.info("Step 5: Using cached architectural analysis")
        
        # ============================================================
        # Generate Mermaid diagram from analysis
        # ============================================================
        logger.info("Step 6: Generating Mermaid diagram from analysis...")
        
        mermaid_agent = MermaidCodeAgent(llm_client, output_dir=str(OUTPUT_DIR))
        logger.info("Mermaid diagram agent initialized")
        
        # Generate Mermaid diagram
        mermaid_code = await mermaid_agent.generate_diagram(
            analysis_output=analysis_result,
            repo_name=repo_name,
            repo_owner=repo_owner
        )
        logger.info("✓ Mermaid diagram generation completed")
        
        # ============================================================
        # Store Mermaid diagram
        # ============================================================
        logger.info("Step 7: Storing Mermaid diagram...")
        
        diagram_path = await mermaid_agent.save_diagram(
            mermaid_code=mermaid_code,
            repo_name=repo_name,
            repo_owner=repo_owner,
            output_dir=file_status['current_dir']
        )
        logger.info(f"✓ Mermaid diagram saved to {diagram_path}")
        
        # ============================================================
        # Display results
        # ============================================================
        logger.info("✓ Workflow complete: Full pipeline executed")
        
        print("\n" + "="*60)
        print("GENERATED MERMAID DIAGRAM")
        print("="*60)
        print(mermaid_code)
        print("="*60 + "\n")
        
        print(f"\nAll outputs saved to: {file_status['repo_dir']}/")
        print(f"  - current/analysis.json: Architecture analysis")
        print(f"  - current/mermaid_diagram.mmd: Architecture diagram")
        print(f"  - current/parsed_metadata.json: Parsed code structure")
        print(f"  - current/metadata.json: Repository metadata")
        print(f"  - events/: Ready for incremental updates\n")
        
        # Print detailed statistics
        print("Detailed Analysis:")
        print(f"Total Files Analyzed: {len(parsed_metadata.get('files', []))}")
        print(f"Total Functions: {len(parsed_metadata.get('call_graph', []))}")
        print(f"Execution Flows Traced: {len(parsed_metadata.get('execution_flows', []))}")
        
        return analysis_result
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error during analysis: {e}", exc_info=True)
        sys.exit(1)


async def test_with_sample_repo():
    """Test with a sample repository"""
    logger.info("Running test with sample repository")
    
    # Test with a small public Python repository
    sample_repo = "username/repo-name"  # Replace with actual repo
    
    try:
        result = await main(
            repo_url=sample_repo,
            entry_points=["main.py", "app.py", "index.py"],
            output_file="sample_analysis.json"
        )
        logger.info("Test completed successfully")
        return result
    except Exception as e:
        logger.error(f"Test failed: {e}")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="GitViz - GitHub Repository Visualization Tool"
    )
    parser.add_argument(
        "repository",
        help="GitHub repository (e.g., 'owner/repo' or full URL)"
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
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run in test mode with sample repository"
    )
    
    args = parser.parse_args()
    
    if args.test:
        # For testing, you'll need to configure a real repository
        print("Test mode not fully configured. Please provide a real repository URL.")
        print("Usage: python main.py owner/repo --output analysis.json")
    else:
        if not args.repository:
            parser.print_help()
            sys.exit(1)
        
        asyncio.run(main(
            repo_url=args.repository,
            entry_points=args.entry_points,
            output_file=args.output
        ))

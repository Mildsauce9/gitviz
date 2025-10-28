"""Repository API routes"""
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, AsyncGenerator, Callable
from motor.motor_asyncio import AsyncIOMotorDatabase
from core.database import get_database
from core.models import RepositoryResponse, AnalyzeRepositoryRequest
from agents.analyzer_agent import DeterministicAnalyzerAgent
from agents.semantic_purpose_agent import SemanticPurposeAgent
from agents.code_smell_risk_agent import CodeSmellRiskAgent
from agents.summarizer_agent import SummarizerAgent
from repositories.repository_repository import RepositoryRepository
from repositories.parsed_metadata_repository import ParsedMetadataRepository
from repositories.analysis_repository import AnalysisRepository
from services.repository_service import RepositoryService
from services.parsed_metadata_service import ParsedMetadataService
from services.analysis_service import AnalysisService
from tools import GitHubReader, LanguageDetector, ParseAst
from agents.mermaid_code_agent import MermaidCodeAgent
from utils.parser import convert_to_json_serializable

from llm.client import GeminiClient
from utils.config import Config
from utils.logger import logger
import re
import json
import asyncio
import time
from queue import Queue
from threading import Thread
from pathlib import Path
from datetime import datetime

router = APIRouter(prefix="/api/repositories", tags=["repositories"])


def clean_unicode_data(obj: Any) -> Any:
    """
    Recursively clean unicode escape sequences from strings in the data structure.
    Converts \\uXXXX escape sequences to actual unicode characters.
    """
    if isinstance(obj, str):
        # Try to decode unicode escape sequences
        try:
            # First encode to raw bytes, then decode unicode escapes
            return obj.encode('utf-8').decode('unicode_escape').encode('latin1').decode('utf-8')
        except (UnicodeDecodeError, UnicodeEncodeError):
            # If that fails, just return the original string
            return obj
    elif isinstance(obj, dict):
        return {key: clean_unicode_data(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [clean_unicode_data(item) for item in obj]
    else:
        return obj


def filter_high_importance_nodes(analysis_output: Dict[str, Any]) -> Dict[str, Any]:
    """
    Filter analysis output to only include files and nodes with high relative importance.
    Removes files where no nodes have high importance.
    
    Args:
        analysis_output: Full analysis output from AnalyzerAgent
        
    Returns:
        Filtered analysis output with only high-importance nodes
    """
    try:
        filtered_output = json.loads(json.dumps(analysis_output))  # Deep copy
        
        analysis = filtered_output.get("analysis", {})
        files = analysis.get("files", [])
        
        filtered_files = []
        total_nodes_before = 0
        total_nodes_after = 0
        
        for file_data in files:
            nodes = file_data.get("nodes", [])
            total_nodes_before += len(nodes)
            
            # Filter nodes to only those with relative_importance == "high"
            high_importance_nodes = [
                node for node in nodes 
                if node.get("relative_importance") == "high"
            ]
            
            # Only include file if it has at least one high-importance node
            if high_importance_nodes:
                file_data["nodes"] = high_importance_nodes
                filtered_files.append(file_data)
                total_nodes_after += len(high_importance_nodes)
        
        analysis["files"] = filtered_files
        
        logger.info(f"[FILTER] Reduced from {len(files)} files to {len(filtered_files)} files with high-importance nodes")
        logger.info(f"[FILTER] Reduced from {total_nodes_before} total nodes to {total_nodes_after} high-importance nodes")
        logger.info(f"[FILTER] Reduction: {((total_nodes_before - total_nodes_after) / total_nodes_before * 100):.1f}% fewer nodes")
        
        return filtered_output
        
    except Exception as e:
        logger.error(f"Error filtering high-importance nodes: {e}", exc_info=True)
        # Return original if filtering fails
        return analysis_output


def save_output_to_file(owner: str, name: str, stage: str, data: Any, extension: str = "json") -> str:
    """
    Save output data to the output/ folder
    
    Args:
        owner: Repository owner
        name: Repository name
        stage: Stage name (e.g., 'parsed_metadata', 'analysis', 'mermaid', 'track_b')
        data: Data to save
        extension: File extension (default: json)
    
    Returns:
        Path to saved file
    """
    try:
        # Create output directory structure: output/{owner}_{name}/
        output_dir = Path("output") / f"{owner}_{name}"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stage}_{timestamp}.{extension}"
        filepath = output_dir / filename
        
        # Save data
        if extension == "json":
            # Convert data to JSON-serializable format first
            serializable_data = convert_to_json_serializable(data)
            # Clean unicode escape sequences
            cleaned_data = clean_unicode_data(serializable_data)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(cleaned_data, f, indent=2, ensure_ascii=False)
        else:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(str(data))
        
        logger.info(f"Saved {stage} output to: {filepath}")
        return str(filepath)
    except Exception as e:
        logger.error(f"Error saving output to file: {e}")
        return ""


async def get_repository_service(db: AsyncIOMotorDatabase = Depends(get_database)) -> RepositoryService:
    """Dependency to get RepositoryService"""
    repo = RepositoryRepository(db)
    return RepositoryService(repo)


def parse_github_url(url: str) -> Dict[str, str]:
    """Parse GitHub URL to extract owner and repo name"""
    patterns = [
        r"github\.com/([^/]+)/([^/]+)",
        r"github\.com/([^/]+)/([^/]+)\.git",
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            owner, name = match.groups()
            # Remove .git suffix if present
            name = name.replace('.git', '')
            return {"owner": owner, "name": name}
    
    raise ValueError("Invalid GitHub URL format")


@router.post("/analyze/stream")
async def analyze_repository_stream(
    request: Dict[str, Any],
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Streaming endpoint: Parse GitHub URL, check cache, analyze, generate Mermaid diagram with real-time updates
    
    Request body:
    {
        "github_url": "https://github.com/owner/repo"
    }
    
    Returns:
    Server-Sent Events (SSE) stream with progress updates
    """
    
    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            github_url = request.get("github_url")
            if not github_url:
                yield f"data: {json.dumps({'error': 'github_url is required'})}\n\n"
                return
            
            # Parse GitHub URL
            yield f"data: {json.dumps({'status': 'parsing_url', 'message': '🔗 Parsing GitHub URL...'})}\n\n"
            await asyncio.sleep(0.1)
            
            try:
                parsed = parse_github_url(github_url)
                owner = parsed["owner"]
                name = parsed["name"]
                yield f"data: {json.dumps({'status': 'url_parsed', 'message': f'✓ Repository identified: {owner}/{name}'})}\n\n"
            except ValueError as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
                return
            
            # Initialize services
            repo_service = RepositoryService(RepositoryRepository(db))
            metadata_service = ParsedMetadataService(ParsedMetadataRepository(db))
            analysis_service = AnalysisService(AnalysisRepository(db))
            
            # Get or create repository
            yield f"data: {json.dumps({'status': 'checking_db', 'message': '🔍 Checking database for existing analysis...'})}\n\n"
            repo = await repo_service.get_or_create_repository(
                owner=owner,
                name=name,
                github_url=github_url
            )
            repository_id = str(repo["_id"])
            
            # Check for existing analysis
            existing_analysis = await analysis_service.get_analysis(repository_id)
            
            if existing_analysis and existing_analysis.get("mermaid_diagram"):
                logger.info(f"[SSE] Found cached analysis for {owner}/{name}, returning cached result")
                yield f"data: {json.dumps({'status': 'cached', 'message': '✓ Found cached analysis!'})}\n\n"
                await asyncio.sleep(0.01)
                
                metadata = await metadata_service.get_parsed_metadata(repository_id)
                
                result = {
                    "repository_id": repository_id,
                    "owner": owner,
                    "name": name,
                    "analysis_id": str(existing_analysis["_id"]),
                    "mermaid_diagram": existing_analysis["mermaid_diagram"],
                    "metadata": convert_to_json_serializable(metadata),
                    "status": "cached"
                }
                yield f"data: {json.dumps({'status': 'complete', 'result': result})}\n\n"
                await asyncio.sleep(0.01)
                logger.info(f"[SSE] Cached analysis stream complete for {owner}/{name}")
                return
            
            # No cached analysis, run full workflow
            yield f"data: {json.dumps({'status': 'starting_analysis', 'message': '🚀 Starting fresh analysis...'})}\n\n"
            
            # Import tools
            
            # Initialize LLM client
            yield f"data: {json.dumps({'status': 'init_llm', 'message': '🤖 Initializing AI agents...'})}\n\n"
            llm_client = GeminiClient(api_key=Config.GEMINI_API_KEY)
            
            # Initialize tools
            github_reader = GitHubReader(access_token=Config.GITHUB_TOKEN)
            language_detector = LanguageDetector()
            
            tools = {
                'github_reader': github_reader,
                'language_detector': language_detector
            }
            
            # Step 1: Parse repository
            yield f"data: {json.dumps({'status': 'parsing', 'message': '📝 Step 1/3: Parsing repository structure...'})}\n\n"
            await asyncio.sleep(0.1)  # Allow client to receive
            
            parser = ParseAst(llm_client=llm_client, tools=tools)
            
            yield f"data: {json.dumps({'status': 'parsing_progress', 'message': '  → Connecting to GitHub...'})}\n\n"
            await asyncio.sleep(0.05)
            
            # Create an asyncio Queue for SSE streaming from callback
            progress_queue = asyncio.Queue()
            parse_result_queue = asyncio.Queue()
            
            def on_file_parsed(current, total, file_path, progress_message=None, **kwargs):
                """Synchronous callback for file parsing progress - pushes to queue"""
                # Handle both 'progress_message' and 'message' parameters
                message = progress_message or kwargs.get('message', '')
                logger.info(f"[CALLBACK] Progress: {current}/{total} - {file_path[:50]}")
                # Put progress update into queue (non-blocking, no await needed)
                try:
                    progress_queue.put_nowait({
                        'current': current,
                        'total': total,
                        'file_path': file_path,
                        'message': message
                    })
                    logger.debug(f"[CALLBACK] Successfully queued progress update")
                except Exception as e:
                    logger.error(f"[CALLBACK ERROR] Failed to queue progress: {e}")
            
            # Create the parsing coroutine — wrap with GitHub connection validation
            async def run_parse_and_queue():
                """Run the parsing and put result in queue — with GitHub error handling"""
                try:
                    # Check if we have cached parsed metadata from a previous run
                    cached_metadata = await metadata_service.get_parsed_metadata(repository_id)
                    if cached_metadata:
                        logger.info(f"[PARSE] Found cached parsed metadata for {owner}/{name}, skipping fresh GitHub parse")
                        # Return cached metadata as parse result to continue analysis
                        await parse_result_queue.put(('result', cached_metadata))
                        await progress_queue.put(None)
                        return
                    
                    # No cached metadata, need to connect to GitHub for fresh parse
                    logger.info(f"[PARSE] No cached metadata, attempting GitHub connection for {owner}/{name}")
                    try:
                        github_reader.connect_to_repo(f"{owner}/{name}")
                        repo_info = github_reader.get_repo_info()
                        logger.info(f"[PARSE] Successfully connected to {owner}/{name}")
                    except (ValueError, Exception) as gh_err:
                        error_msg = f"Failed to access GitHub repository: {str(gh_err)}"
                        logger.error(f"[PARSE] {error_msg}")
                        await parse_result_queue.put(('error', ValueError(error_msg)))
                        await progress_queue.put(None)
                        return
                    
                    # Now run the full parsing
                    parse_coro = parser.analyze_repository(
                        repo_url=github_url,
                        entry_points=request.get("entry_points", ["main.py", "app.py", "index.py", "index.js"]),
                        progress_callback=on_file_parsed
                    )
                    result = await parse_coro
                    await parse_result_queue.put(('result', result))
                    # Signal end of progress updates
                    await progress_queue.put(None)
                except Exception as e:
                    logger.error(f"[PARSE] Parsing error: {type(e).__name__}: {e}")
                    await parse_result_queue.put(('error', e))
                    await progress_queue.put(None)
            
            # Schedule the parsing task
            parse_task = asyncio.create_task(run_parse_and_queue())
            
            # Stream progress updates from queue as SSE events
            logger.info("[SSE] Starting to stream parsing progress...")
            # Track last heartbeat so we don't spam empty events
            last_heartbeat = time.time()

            while True:
                try:
                    # Wait for progress update with timeout
                    progress_data = await asyncio.wait_for(progress_queue.get(), timeout=0.5)
                    
                    # None signals end of progress updates
                    if progress_data is None:
                        logger.info("[SSE] Progress streaming complete")
                        break
                    
                    # Send progress update as SSE
                    current = progress_data['current']
                    total = progress_data['total']
                    message = progress_data['message']
                    progress_pct = int((current / total) * 100) if total > 0 else 0
                    
                    logger.info(f"[SSE SEND] {current}/{total} ({progress_pct}%) - {message[:50]}")
                    # Send SSE and give the event loop a tiny moment to flush the transport
                    yield f"data: {json.dumps({'status': 'parsing_file', 'message': message, 'progress': {'current': current, 'total': total, 'percentage': progress_pct}})}\n\n"
                    await asyncio.sleep(0.01)
                    
                except asyncio.TimeoutError:
                    # No update received, continue waiting
                    # Emit a small heartbeat periodically so clients and proxies flush
                    if parse_task.done():
                        logger.debug("[SSE] Parse task done, breaking")
                        break
                    now = time.time()
                    if now - last_heartbeat > 2.0:
                        try:
                            yield f"data: {json.dumps({'status': 'heartbeat', 'message': 'still parsing'})}\n\n"
                            await asyncio.sleep(0.01)
                        except Exception:
                            pass
                        last_heartbeat = now
                    continue
                except Exception as e:
                    logger.error(f"[SSE ERROR] {e}")
                    break
            
            # Get the result from queue
            result_type, result_data = await parse_result_queue.get()
            if result_type == 'error':
                # Format error for SSE (clean error message)
                error_str = str(result_data)
                logger.error(f"[SSE] Reporting error to client: {error_str}")
                yield f"data: {json.dumps({'error': error_str, 'status': 'github_error'})}\n\n"
                return
            parsed_data = result_data
            
            total_files = len(parsed_data.get("files", []))
            yield f"data: {json.dumps({'status': 'parsing_complete', 'message': f'  ✓ Analyzed {total_files} files'})}\n\n"
            await asyncio.sleep(0.1)
            
            # Save parsed metadata to database and file
            yield f"data: {json.dumps({'status': 'saving_metadata', 'message': '  → Saving parsed data...'})}\n\n"
            repo_info = parsed_data.get("repository", {})
            metadata_id = await metadata_service.save_parsed_metadata(
                repository_id=repository_id,
                parsed_data=parsed_data,
                repository_info=repo_info
            )
            
            # Save parsed metadata to output/ folder
            save_output_to_file(owner, name, "1_parsed_metadata", parsed_data, "json")
            
            yield f"data: {json.dumps({'status': 'metadata_saved', 'message': '  ✓ Metadata saved'})}\n\n"
            
            # ============================================================
            # SCREEN 1 COMPLETE: Parsing Files
            # ============================================================
            logger.info("[SCREEN TRANSITION] Parsing complete. Moving to Screen 2: Analyzing with AI")
            yield f"data: {json.dumps({'status': 'screen_change', 'screen': 'parsing_complete', 'message': '✅ Parsing complete!'})}\n\n"
            await asyncio.sleep(0.2)
            
            # Step 2: Analyze architecture
            yield f"data: {json.dumps({'status': 'screen_analyzing_ai', 'screen': 'analyzing_with_ai', 'message': '� Screen 2: Analyzing with AI...'})}\n\n"
            await asyncio.sleep(0.1)
            
            analyzer = DeterministicAnalyzerAgent()
            
            # Create callback for analyzer updates
            def analyzer_callback(message):
                """Callback for analyzer progress"""
                # Store messages to yield later (can't yield from sync callback)
                analyzer_messages.append(message)
            
            analyzer_messages = []
            
            # Start analysis task
            analysis_task = asyncio.create_task(
                analyzer.analyze(
                    parsed_metadata=parsed_data,
                    repo_name=name,
                    repo_owner=owner,
                    stream_callback=analyzer_callback
                )
            )
            
            # Stream analyzer messages
            last_msg_count = 0
            while not analysis_task.done():
                await asyncio.sleep(0.3)
                if len(analyzer_messages) > last_msg_count:
                    for msg in analyzer_messages[last_msg_count:]:
                        yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': msg})}\n\n"
                    last_msg_count = len(analyzer_messages)
            
            # Get final messages
            if len(analyzer_messages) > last_msg_count:
                for msg in analyzer_messages[last_msg_count:]:
                    yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': msg})}\n\n"
            
            analysis_output = await analysis_task
            
            # Save analysis output to output/ folder
            save_output_to_file(owner, name, "2_analysis_output", analysis_output, "json")
            
            yield f"data: {json.dumps({'status': 'analyzing_complete', 'message': '  ✓ Architecture analysis complete'})}\n\n"
            await asyncio.sleep(0.1)
            
            # ============================================================
            # FILTER FOR TRACK B: Only high-importance nodes
            # ============================================================
            logger.info("[FILTER] Preparing filtered analysis for Track B (high-importance nodes only)")
            filtered_analysis_for_track_b = filter_high_importance_nodes(analysis_output)
            
            # ============================================================
            # PARALLEL EXECUTION: Track A (Mermaid) and Track B (Analysis)
            # ============================================================
            yield f"data: {json.dumps({'status': 'starting_tracks', 'message': '🚀 Starting Track A (Diagram) and Track B (Analysis) in parallel...'})}\n\n"
            await asyncio.sleep(0.1)
            
            # --- Track A: Mermaid Diagram Generation (Background) ---
            mermaid_agent = MermaidCodeAgent(llm_client=llm_client)
            mermaid_messages = []
            
            def mermaid_callback(message):
                """Callback for mermaid generation progress"""
                logger.debug(f"[Track A] [Mermaid] Callback: {message}")
                mermaid_messages.append(message)
            
            async def track_a_mermaid():
                """Track A: Generate Mermaid diagram (background)"""
                track_a_start_time = time.time()
                logger.info("[Track A] [Mermaid] Starting Mermaid diagram generation (parallel with Track B)")
                try:
                    result = await mermaid_agent.generate_diagram(
                        analysis_output=analysis_output,
                        repo_name=name,
                        repo_owner=owner,
                        stream_callback=mermaid_callback
                    )
                    elapsed = time.time() - track_a_start_time
                    logger.info(f"[Track A] [Mermaid] Diagram generation complete in {elapsed:.2f}s ({len(result)} chars)")
                    return result
                except asyncio.TimeoutError as e:
                    elapsed = time.time() - track_a_start_time
                    logger.error(f"[Track A] [Mermaid] TIMEOUT after {elapsed:.2f}s: {e}", exc_info=True)
                    raise
                except Exception as e:
                    elapsed = time.time() - track_a_start_time
                    logger.error(f"[Track A] [Mermaid] ERROR after {elapsed:.2f}s: {type(e).__name__}: {e}", exc_info=True)
                    raise
            
            # --- Track B: Semantic, Code Smell, Summary (Foreground) ---
            # Create queue for Track B LLM thinking streaming
            track_b_llm_queue = asyncio.Queue()
            
            async def send_track_b_llm(sse_message: str):
                """Send Track B LLM SSE message to queue"""
                try:
                    logger.debug(f"[Track B SSE] Queueing message: {sse_message[:80]}...")
                    await track_b_llm_queue.put(sse_message)
                    logger.debug(f"[Track B SSE] Message queued successfully")
                except Exception as e:
                    logger.error(f"[Track B SSE] Error queuing message: {e}")
            
            async def track_b_analysis():
                """Track B: LLM enrichments pipeline with streaming"""
                results = {}
                track_b_step_start = time.time()
                
                try:
                    # Step 1: Semantic Purpose Analysis (using filtered data)
                    step1_start = time.time()
                    logger.info("[Track B] [STEP 1/3] Starting Semantic Purpose Analysis")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_starting', 'agent': 'Semantic Purpose Analysis', 'message': '🔍 Track B (1/3): Analyzing semantic purpose of code...'})}\n\n")
                    
                    semantic_agent = SemanticPurposeAgent(llm_client)
                    results['semantic'] = await semantic_agent.analyze(
                        analysis_results=filtered_analysis_for_track_b,
                        repo_name=name,
                        repo_owner=owner,
                        stream_callback=send_track_b_llm
                    )
                    step1_elapsed = time.time() - step1_start
                    logger.info(f"[Track B] [STEP 1/3] Semantic Purpose Analysis complete in {step1_elapsed:.2f}s")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_complete', 'agent': 'Semantic Purpose Analysis', 'elapsed': step1_elapsed})}\n\n")
                    
                    # Step 2: Code Smell & Risk Analysis
                    step2_start = time.time()
                    logger.info("[Track B] [STEP 2/3] Starting Code Smell Analysis")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_starting', 'agent': 'Code Smell Analysis', 'message': '⚠️ Track B (2/3): Analyzing code smells and risks...'})}\n\n")
                    
                    code_smell_agent = CodeSmellRiskAgent(llm_client)
                    results['code_smell'] = await code_smell_agent.analyze(
                        semantic_results=results['semantic'],
                        repo_name=name,
                        repo_owner=owner,
                        stream_callback=send_track_b_llm
                    )
                    step2_elapsed = time.time() - step2_start
                    logger.info(f"[Track B] [STEP 2/3] Code Smell Analysis complete in {step2_elapsed:.2f}s")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_complete', 'agent': 'Code Smell Analysis', 'elapsed': step2_elapsed})}\n\n")
                    
                    # Step 3: Summary Generation
                    step3_start = time.time()
                    logger.info("[Track B] [STEP 3/3] Starting Summary Generation")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_starting', 'agent': 'Summary Generation', 'message': '📝 Track B (3/3): Generating final summary...'})}\n\n")
                    
                    summarizer_agent = SummarizerAgent(llm_client)
                    results['final'] = await summarizer_agent.analyze(
                        risk_results=results['code_smell'],
                        repo_name=name,
                        repo_owner=owner,
                        stream_callback=send_track_b_llm
                    )
                    step3_elapsed = time.time() - step3_start
                    logger.info(f"[Track B] [STEP 3/3] Summary Generation complete in {step3_elapsed:.2f}s")
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_complete', 'agent': 'Summary Generation', 'elapsed': step3_elapsed})}\n\n")
                    
                except asyncio.TimeoutError as e:
                    logger.error(f"[Track B] TIMEOUT ERROR after {time.time() - track_b_step_start:.2f}s: {e}", exc_info=True)
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_error', 'agent': 'Track B', 'error': f'Timeout: {str(e)}'})}\n\n")
                    raise
                except Exception as e:
                    elapsed = time.time() - track_b_step_start
                    logger.error(f"[Track B] ERROR after {elapsed:.2f}s: {type(e).__name__}: {e}", exc_info=True)
                    await send_track_b_llm(f"data: {json.dumps({'status': 'llm_error', 'agent': 'Track B', 'error': str(e)})}\n\n")
                    raise
                finally:
                    # Signal end of Track B LLM stream
                    await track_b_llm_queue.put(None)
                
                track_b_total = time.time() - track_b_step_start
                logger.info(f"[Track B] ALL STEPS complete in {track_b_total:.2f}s")
                return results
            
            # Start both tracks (log start times)
            logger.info("Starting Track A (Mermaid) and Track B (Analysis) tasks in parallel")
            track_a_start = time.time()
            track_a_task = asyncio.create_task(track_a_mermaid())
            track_b_start = time.time()
            track_b_task = asyncio.create_task(track_b_analysis())
            
            # Give tasks a moment to start
            await asyncio.sleep(0.01)
            logger.info("[PARALLEL] Both tasks started, monitoring progress...")
            
            # ============================================================
            # CONCURRENT EXECUTION: Monitor both tracks, prioritize Track A
            # ============================================================
            yield f"data: {json.dumps({'status': 'parallel_execution', 'message': '🔄 Running diagram generation and analysis in parallel...'})}\n\n"
            await asyncio.sleep(0.1)
            
            track_a_complete = False
            track_b_complete = False
            track_b_results = None
            mermaid_diagram = None
            analysis_id = None
            last_heartbeat = time.time()
            
            # Main loop: monitor both tracks with asyncio.wait for true parallelism
            pending_tasks = {track_a_task, track_b_task}
            
            while not (track_a_complete and track_b_complete):
                # Wait for any task to complete or timeout for queue check
                done, pending_tasks = await asyncio.wait(
                    pending_tasks,
                    timeout=0.3,
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # Process completed tasks
                for completed_task in done:
                    if completed_task == track_a_task and not track_a_complete:
                        try:
                            mermaid_diagram = await completed_task
                            track_a_elapsed = time.time() - track_a_start
                            logger.info(f"[SSE] Track A (Mermaid) completed in {track_a_elapsed:.2f}s - IMMEDIATELY sending diagram_ready event")
                            track_a_complete = True
                            
                            # Save mermaid diagram to output/ folder as .mmd file
                            save_output_to_file(owner, name, "3_mermaid_diagram", mermaid_diagram, "mmd")
                            
                            # Save diagram immediately
                            logger.info("[SSE] Saving diagram to database NOW...")
                            analysis_id = await analysis_service.save_analysis(
                                repository_id=repository_id,
                                analysis_output=analysis_output,
                                mermaid_diagram=mermaid_diagram,
                                semantic_enrichment=None,
                                code_smell_analysis=None,
                                final_summary=None
                            )
                            logger.info(f"[SSE] Diagram saved with analysis_id: {analysis_id}")
                            
                            # Send diagram_ready event - Frontend navigates to results
                            metadata = await metadata_service.get_parsed_metadata(repository_id)
                            diagram_ready_result = {
                                "repository_id": repository_id,
                                "owner": owner,
                                "name": name,
                                "analysis_id": analysis_id,
                                "mermaid_diagram": mermaid_diagram,
                                "metadata": convert_to_json_serializable(metadata),
                                "status": "diagram_ready",
                                "track_b_complete": False
                            }
                            
                            logger.info("[SSE] SENDING diagram_ready event to frontend NOW")
                            yield f"data: {json.dumps({'status': 'diagram_ready', 'message': '✅ Diagram ready! Loading results...', 'result': diagram_ready_result})}\n\n"
                            await asyncio.sleep(0.05)
                            logger.info("[SSE] diagram_ready event sent successfully")
                            
                        except Exception as e:
                            logger.error(f"[SSE] Error in Track A: {e}", exc_info=True)
                            yield f"data: {json.dumps({'status': 'error', 'message': f'Track A error: {str(e)}'})}\n\n"
                    
                    elif completed_task == track_b_task and not track_b_complete:
                        try:
                            track_b_results = await completed_task
                            track_b_elapsed = time.time() - track_b_start
                            logger.info(f"[SSE] Track B completed in {track_b_elapsed:.2f}s")
                            track_b_complete = True
                            
                            yield f"data: {json.dumps({'status': 'track_b_analysis_complete', 'message': '✓ Track B analysis complete'})}\n\n"
                            await asyncio.sleep(0.01)
                            
                        except Exception as e:
                            logger.error(f"[SSE] Error in Track B: {e}", exc_info=True)
                            yield f"data: {json.dumps({'status': 'track_b_error', 'message': f'Track B error: {str(e)}'})}\n\n"
                            track_b_complete = True  # Mark as complete to exit loop
                
                # Try to get Track B LLM streaming messages (non-blocking)
                try:
                    llm_message = track_b_llm_queue.get_nowait()
                    
                    if llm_message is None:
                        # Track B signaled completion via queue
                        logger.debug("[SSE] Track B signaled completion via queue")
                    else:
                        # Forward LLM message to client
                        yield llm_message
                        await asyncio.sleep(0.01)
                        
                except asyncio.QueueEmpty:
                    # No LLM message available
                    pass
                
                # Send periodic heartbeat
                now = time.time()
                if now - last_heartbeat > 3.0:
                    status_msg = []
                    if not track_a_complete:
                        status_msg.append("Track A (diagram) running")
                    if not track_b_complete:
                        status_msg.append("Track B (analysis) running")
                    
                    if status_msg:
                        yield f"data: {json.dumps({'status': 'heartbeat', 'message': ', '.join(status_msg) + '...'})}\n\n"
                        await asyncio.sleep(0.01)
                    last_heartbeat = now
            
            # ============================================================
            # UPDATE WITH TRACK B RESULTS (Track B completed while user views diagram)
            # ============================================================
            # Ensure Track B results were successfully collected
            if track_b_results is None:
                logger.error("[SSE] Track B results not collected!")
                yield f"data: {json.dumps({'error': 'Failed to collect Track B results', 'status': 'track_b_error'})}\n\n"
                # Don't return - diagram is already saved and displayed
            else:
                # Extract Track B results
                semantic_result = track_b_results.get('semantic', {})
                code_smell_result = track_b_results.get('code_smell', {})
                final_result = track_b_results.get('final', {})
                
                # Save Track B results to output/ folder
                save_output_to_file(owner, name, "4_track_b_results", {
                    "semantic_enrichment": semantic_result,
                    "code_smell_analysis": code_smell_result,
                    "final_summary": final_result
                }, "json")
                
                # Update analysis with Track B results
                yield f"data: {json.dumps({'status': 'updating_track_b', 'message': '💾 Saving Track B analysis results...'})}\n\n"
                success = await analysis_service.update_track_b_enrichments(
                    analysis_id=analysis_id,
                    semantic_enrichment=semantic_result,
                    code_smell_analysis=code_smell_result,
                    final_summary=final_result
                )
                
                if success:
                    logger.info(f"[SSE] Track B results saved successfully for analysis {analysis_id}")
                    
                    # Send Track B complete event
                    track_b_result = {
                        "repository_id": repository_id,
                        "analysis_id": analysis_id,
                        "semantic_enrichment": semantic_result,
                        "code_smell_analysis": code_smell_result,
                        "final_summary": final_result,
                        "status": "track_b_complete"
                    }
                    
                    yield f"data: {json.dumps({'status': 'track_b_complete', 'message': '🎉 Track B analysis complete!', 'result': track_b_result})}\n\n"
                else:
                    logger.error(f"[SSE] Failed to save Track B results for analysis {analysis_id}")
                    yield f"data: {json.dumps({'status': 'track_b_error', 'message': '⚠️ Failed to save Track B results'})}\n\n"
            
            # Send final completion event
            await asyncio.sleep(0.1)
            yield f"data: {json.dumps({'status': 'complete', 'message': '🎉 All analysis complete!'})}\n\n"
            
        except Exception as e:
            logger.error(f"Error in streaming analysis: {e}", exc_info=True)
            yield f"data: {json.dumps({'error': str(e), 'status': 'error'})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.post("/analyze")
async def analyze_repository_workflow(
    request: Dict[str, Any],
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Complete workflow: Parse GitHub URL, check cache, analyze, generate Mermaid diagram
    
    Request body:
    {
        "github_url": "https://github.com/owner/repo"
    }
    
    Returns:
    {
        "repository_id": "...",
        "owner": "...",
        "name": "...",
        "analysis_id": "...",
        "mermaid_diagram": "...",
        "metadata": {...},
        "status": "cached" | "analyzed"
    }
    """
    try:
        github_url = request.get("github_url")
        if not github_url:
            raise HTTPException(status_code=400, detail="github_url is required")
        
        # Parse GitHub URL
        logger.info(f"Parsing GitHub URL: {github_url}")
        try:
            parsed = parse_github_url(github_url)
            owner = parsed["owner"]
            name = parsed["name"]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
        # Initialize services
        repo_service = RepositoryService(RepositoryRepository(db))
        metadata_service = ParsedMetadataService(ParsedMetadataRepository(db))
        analysis_service = AnalysisService(AnalysisRepository(db))
        
        # Step 1: Get or create repository
        logger.info(f"Getting or creating repository: {owner}/{name}")
        repo = await repo_service.get_or_create_repository(
            owner=owner,
            name=name,
            github_url=github_url
        )
        repository_id = str(repo["_id"])
        
        # Step 2: Check for existing analysis
        logger.info(f"Checking for cached analysis for repository: {repository_id}")
        existing_analysis = await analysis_service.get_analysis(repository_id)
        
        if existing_analysis and existing_analysis.get("mermaid_diagram"):
            logger.info(f"Found cached analysis for repository: {repository_id}")
            
            # Get metadata for statistics
            metadata = await metadata_service.get_metadata(repository_id)
            
            return {
                "repository_id": repository_id,
                "owner": owner,
                "name": name,
                "analysis_id": str(existing_analysis["_id"]),
                "mermaid_diagram": existing_analysis["mermaid_diagram"],
                "metadata": metadata,
                "status": "cached"
            }
        
        # Step 3: If no cached analysis, we need to run the full workflow
        # Import here to avoid circular dependencies

        
        logger.info(f"No cached analysis found. Running full workflow for: {owner}/{name}")
        
        # Initialize LLM client 
        llm_client = GeminiClient(api_key=Config.GEMINI_API_KEY)
        logger.info("Gemini LLM client initialized")
        
        # Initialize tools
        github_reader = GitHubReader(access_token=Config.GITHUB_TOKEN)
        language_detector = LanguageDetector()
        
        tools = {
            'github_reader': github_reader,
            'language_detector': language_detector
        }
        
        # Parse the repository
        logger.info("Step 1/3: Parsing repository with AST...")
        parser = ParseAst(llm_client=llm_client, tools=tools)
        parsed_data = await parser.analyze_repository(
            repo_url=github_url,
            entry_points=request.get("entry_points", ["main.py", "app.py", "index.py", "index.js"])
        )
        
        # Save parsed metadata using the correct method
        logger.info("Saving parsed metadata to database...")
        repo_info = parsed_data.get("repository", {})
        metadata_id = await metadata_service.save_parsed_metadata(
            repository_id=repository_id,
            parsed_data=parsed_data,
            repository_info=repo_info
        )
        logger.info(f"Parsed metadata saved: {metadata_id}")
        
        # Analyze the repository
        logger.info("Step 2/3: Analyzing architecture with AI...")
        analyzer = DeterministicAnalyzerAgent()
        analysis_output = await analyzer.analyze(
            parsed_metadata=parsed_data,
            repo_name=name,
            repo_owner=owner
        )
        
        # Generate Mermaid diagram
        logger.info("Step 3/3: Generating Mermaid diagram...")
        mermaid_agent = MermaidCodeAgent(llm_client=llm_client)
        mermaid_diagram = await mermaid_agent.generate_diagram(
            analysis_output=analysis_output,
            repo_name=name,
            repo_owner=owner
        )
        
        # Save analysis using the correct method
        logger.info("Saving analysis to database...")
        analysis_id = await analysis_service.save_analysis(
            repository_id=repository_id,
            analysis_output=analysis_output,
            mermaid_diagram=mermaid_diagram
        )
        logger.info(f"Analysis saved: {analysis_id}")
        
        logger.info(f"Successfully completed analysis for repository: {repository_id}")
        
        # Get metadata for response
        metadata = await metadata_service.get_parsed_metadata(repository_id)
        
        return {
            "repository_id": repository_id,
            "owner": owner,
            "name": name,
            "analysis_id": analysis_id,
            "mermaid_diagram": mermaid_diagram,
            "metadata": metadata,
            "status": "analyzed"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in analyze workflow: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.post("", response_model=RepositoryResponse)
async def analyze_repository(
    request: AnalyzeRepositoryRequest,
    service: RepositoryService = Depends(get_repository_service)
):
    """
    Analyze a GitHub repository
    
    Creates or retrieves a repository and starts/retrieves analysis
    """
    try:
        logger.info(f"Request to analyze repository: {request.owner}/{request.name}")
        
        # Get or create repository
        repo = await service.get_or_create_repository(
            owner=request.owner,
            name=request.name,
            github_url=request.github_url
        )
        
        return RepositoryResponse(**repo)
        
    except Exception as e:
        logger.error(f"Error analyzing repository: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{owner}/{name}", response_model=RepositoryResponse)
async def get_repository(
    owner: str,
    name: str,
    service: RepositoryService = Depends(get_repository_service)
):
    """Get a specific repository by owner and name"""
    try:
        logger.info(f"Fetching repository: {owner}/{name}")
        
        repo = await service.get_repository_by_owner_and_name(owner, name)
        
        if not repo:
            raise HTTPException(
                status_code=404, 
                detail=f"Repository {owner}/{name} not found"
            )
        
        return RepositoryResponse(**repo)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching repository: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/owner/{owner}", response_model=List[RepositoryResponse])
async def get_repositories_by_owner(
    owner: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    service: RepositoryService = Depends(get_repository_service)
):
    """Get all repositories for a specific owner"""
    try:
        logger.info(f"Fetching repositories for owner: {owner}")
        
        repos = await service.get_repositories_by_owner(owner, skip, limit)
        
        return [RepositoryResponse(**repo) for repo in repos]
        
    except Exception as e:
        logger.error(f"Error fetching repositories: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=List[RepositoryResponse])
async def get_recent_repositories(
    limit: int = Query(10, ge=1, le=100),
    service: RepositoryService = Depends(get_repository_service)
):
    """Get recently analyzed repositories"""
    try:
        logger.info("Fetching recent repositories")
        
        repos = await service.get_recent_analyzed(limit)
        
        return [RepositoryResponse(**repo) for repo in repos]
        
    except Exception as e:
        logger.error(f"Error fetching recent repositories: {e}")
        raise HTTPException(status_code=500, detail=str(e))

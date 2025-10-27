"""Repository API routes"""
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, AsyncGenerator, Callable
from motor.motor_asyncio import AsyncIOMotorDatabase
from core.database import get_database
from core.models import RepositoryResponse, AnalyzeRepositoryRequest
from repositories.repository_repository import RepositoryRepository
from repositories.parsed_metadata_repository import ParsedMetadataRepository
from repositories.analysis_repository import AnalysisRepository
from services.repository_service import RepositoryService
from services.parsed_metadata_service import ParsedMetadataService
from services.analysis_service import AnalysisService
from utils.logger import logger
import re
import json
import asyncio
from queue import Queue
from threading import Thread

router = APIRouter(prefix="/api/repositories", tags=["repositories"])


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
                yield f"data: {json.dumps({'status': 'cached', 'message': '✓ Found cached analysis!'})}\n\n"
                metadata = await metadata_service.get_parsed_metadata(repository_id)
                
                from utils.parser import convert_to_json_serializable
                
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
                return
            
            # No cached analysis, run full workflow
            yield f"data: {json.dumps({'status': 'starting_analysis', 'message': '🚀 Starting fresh analysis...'})}\n\n"
            
            # Import tools
            from tools import GitHubReader, LanguageDetector, ParseAst
            from agents.analyzer_agent import AnalyzerAgent
            from agents.mermaid_code_agent import MermaidCodeAgent
            from llm.client import GeminiClient
            from utils.config import Config
            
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
            
            def on_file_parsed(current, total, file_path, progress_message):
                """Synchronous callback for file parsing progress - pushes to queue"""
                logger.info(f"[CALLBACK] Progress: {current}/{total} - {file_path[:50]}")
                # Put progress update into queue (non-blocking, no await needed)
                try:
                    progress_queue.put_nowait({
                        'current': current,
                        'total': total,
                        'file_path': file_path,
                        'message': progress_message
                    })
                    logger.debug(f"[CALLBACK] Successfully queued progress update")
                except Exception as e:
                    logger.error(f"[CALLBACK ERROR] Failed to queue progress: {e}")
            
            # Create the parsing coroutine
            parse_coro = parser.analyze_repository(
                repo_url=github_url,
                entry_points=request.get("entry_points", ["main.py", "app.py", "index.py", "index.js"]),
                progress_callback=on_file_parsed
            )
            
            async def run_parse_and_queue():
                """Run the parsing and put result in queue"""
                try:
                    result = await parse_coro
                    await parse_result_queue.put(('result', result))
                    # Signal end of progress updates
                    await progress_queue.put(None)
                except Exception as e:
                    await parse_result_queue.put(('error', e))
                    await progress_queue.put(None)
            
            # Schedule the parsing task
            parse_task = asyncio.create_task(run_parse_and_queue())
            
            # Stream progress updates from queue as SSE events
            logger.info("[SSE] Starting to stream parsing progress...")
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
                    yield f"data: {json.dumps({'status': 'parsing_file', 'message': message, 'progress': {'current': current, 'total': total, 'percentage': progress_pct}})}\n\n"
                    
                except asyncio.TimeoutError:
                    # No update received, continue waiting
                    if parse_task.done():
                        logger.debug("[SSE] Parse task done, breaking")
                        break
                    continue
                except Exception as e:
                    logger.error(f"[SSE ERROR] {e}")
                    break
            
            # Get the result from queue
            result_type, result_data = await parse_result_queue.get()
            if result_type == 'error':
                raise result_data
            parsed_data = result_data
            
            total_files = len(parsed_data.get("files", []))
            yield f"data: {json.dumps({'status': 'parsing_complete', 'message': f'  ✓ Analyzed {total_files} files'})}\n\n"
            await asyncio.sleep(0.1)
            
            # Save parsed metadata
            yield f"data: {json.dumps({'status': 'saving_metadata', 'message': '  → Saving parsed data...'})}\n\n"
            repo_info = parsed_data.get("repository", {})
            metadata_id = await metadata_service.save_parsed_metadata(
                repository_id=repository_id,
                parsed_data=parsed_data,
                repository_info=repo_info
            )
            yield f"data: {json.dumps({'status': 'metadata_saved', 'message': '  ✓ Metadata saved'})}\n\n"
            
            # Step 2: Analyze architecture
            yield f"data: {json.dumps({'status': 'analyzing', 'message': '🧠 Step 2/3: Analyzing architecture with AI...'})}\n\n"
            await asyncio.sleep(0.1)
            
            analyzer = AnalyzerAgent(llm_client=llm_client)
            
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
            yield f"data: {json.dumps({'status': 'analyzing_complete', 'message': '  ✓ Architecture analysis complete'})}\n\n"
            await asyncio.sleep(0.1)
            
            # Step 3: Generate Mermaid diagram
            yield f"data: {json.dumps({'status': 'generating_diagram', 'message': '🎨 Step 3/3: Generating Mermaid diagram...'})}\n\n"
            await asyncio.sleep(0.1)
            
            mermaid_agent = MermaidCodeAgent(llm_client=llm_client)
            
            # Create callback for mermaid generation updates
            def mermaid_callback(message):
                """Callback for mermaid generation progress"""
                mermaid_messages.append(message)
            
            mermaid_messages = []
            
            # Start mermaid generation task
            mermaid_task = asyncio.create_task(
                mermaid_agent.generate_diagram(
                    analysis_output=analysis_output,
                    repo_name=name,
                    repo_owner=owner,
                    stream_callback=mermaid_callback
                )
            )
            
            # Stream mermaid messages
            last_msg_count = 0
            while not mermaid_task.done():
                await asyncio.sleep(0.3)
                if len(mermaid_messages) > last_msg_count:
                    for msg in mermaid_messages[last_msg_count:]:
                        yield f"data: {json.dumps({'status': 'diagram_progress', 'message': msg})}\n\n"
                    last_msg_count = len(mermaid_messages)
            
            # Get final messages
            if len(mermaid_messages) > last_msg_count:
                for msg in mermaid_messages[last_msg_count:]:
                    yield f"data: {json.dumps({'status': 'diagram_progress', 'message': msg})}\n\n"
            
            mermaid_diagram = await mermaid_task
            yield f"data: {json.dumps({'status': 'diagram_complete', 'message': '  ✓ Mermaid diagram generated'})}\n\n"
            await asyncio.sleep(0.1)
            
            # Save analysis
            yield f"data: {json.dumps({'status': 'saving_analysis', 'message': '💾 Saving analysis results...'})}\n\n"
            analysis_id = await analysis_service.save_analysis(
                repository_id=repository_id,
                analysis_output=analysis_output,
                mermaid_diagram=mermaid_diagram
            )
            
            metadata = await metadata_service.get_parsed_metadata(repository_id)
            
            # Convert to JSON-serializable format
            from utils.parser import convert_to_json_serializable
            
            result = {
                "repository_id": repository_id,
                "owner": owner,
                "name": name,
                "analysis_id": analysis_id,
                "mermaid_diagram": mermaid_diagram,
                "metadata": convert_to_json_serializable(metadata),
                "status": "analyzed"
            }
            
            yield f"data: {json.dumps({'status': 'complete', 'message': '🎉 Analysis complete!', 'result': result})}\n\n"
            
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
        from tools import GitHubReader, LanguageDetector, ParseAst
        from agents.analyzer_agent import AnalyzerAgent
        from agents.mermaid_code_agent import MermaidCodeAgent
        from llm.client import GeminiClient
        from utils.config import Config
        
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
        analyzer = AnalyzerAgent(llm_client=llm_client)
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

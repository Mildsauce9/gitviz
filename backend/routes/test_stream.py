"""
Test endpoint for debugging streaming functionality
"""
import asyncio
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/test", tags=["test"])


@router.get("/stream")
async def test_stream():
    """
    Test streaming endpoint to debug frontend progress bar without full repo analysis
    Simulates the 3-stage analysis process with progress updates
    """
    
    async def generate_test_stream():
        # Stage 1: Parsing (with file-by-file progress)
        yield f"data: {json.dumps({'status': 'parsing', 'message': '📝 Step 1/3: Parsing repository structure...'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'parsing_progress', 'message': '  → Connecting to GitHub...'})}\n\n"
        await asyncio.sleep(0.5)
        
        # Simulate file parsing with progress
        total_files = 10
        for i in range(1, total_files + 1):
            file_name = f"src/module_{i}.py"
            message = f"Parsing {file_name} ({i}/{total_files})"
            progress = {
                'current': i,
                'total': total_files,
                'percentage': int((i / total_files) * 100)
            }
            yield f"data: {json.dumps({'status': 'parsing_file', 'message': message, 'progress': progress})}\n\n"
            await asyncio.sleep(0.3)
        
        yield f"data: {json.dumps({'status': 'parsing_complete', 'message': f'  ✓ Analyzed {total_files} files'})}\n\n"
        await asyncio.sleep(0.5)
        
        # Stage 2: Analyzing
        yield f"data: {json.dumps({'status': 'analyzing', 'message': '🧠 Step 2/3: Analyzing architecture with AI...'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': '  → Identified 10 files, primary language: Python'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': '  → Detected frameworks: Flask'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': '  → Sending to AI for deep analysis...'})}\n\n"
        await asyncio.sleep(0.5)
        
        # Simulate token streaming
        for tokens in [50, 100, 150, 200]:
            yield f"data: {json.dumps({'status': 'analyzing_progress', 'message': f'  → AI processing... ({tokens} tokens generated)'})}\n\n"
            await asyncio.sleep(0.4)
        
        yield f"data: {json.dumps({'status': 'analyzing_complete', 'message': '  ✓ Architecture analysis complete'})}\n\n"
        await asyncio.sleep(0.5)
        
        # Stage 3: Diagram Generation
        yield f"data: {json.dumps({'status': 'generating_diagram', 'message': '🎨 Step 3/3: Generating Mermaid diagram...'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'diagram_progress', 'message': '  → Sending architecture to AI for visualization...'})}\n\n"
        await asyncio.sleep(0.5)
        
        for tokens in [30, 60, 90]:
            yield f"data: {json.dumps({'status': 'diagram_progress', 'message': f'  → AI generating diagram... ({tokens} tokens)'})}\n\n"
            await asyncio.sleep(0.4)
        
        yield f"data: {json.dumps({'status': 'diagram_progress', 'message': '  → Extracting Mermaid code...'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'diagram_progress', 'message': '  → Validating Mermaid syntax...'})}\n\n"
        await asyncio.sleep(0.5)
        
        yield f"data: {json.dumps({'status': 'diagram_complete', 'message': '  ✓ Mermaid diagram generated'})}\n\n"
        await asyncio.sleep(0.5)
        
        # Complete
        result = {
            'repository_id': 'test-repo-123',
            'owner': 'test-owner',
            'name': 'test-repo'
        }
        yield f"data: {json.dumps({'status': 'complete', 'message': '🎉 Analysis complete!', 'result': result})}\n\n"
    
    return StreamingResponse(
        generate_test_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )

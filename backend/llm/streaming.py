"""SSE streaming utilities for LLM responses"""
import json
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class SSELLMStreamer:
    """Helper to stream LLM thinking and responses via SSE to frontend"""
    
    def __init__(self, sse_send_func: Callable):
        """
        Initialize SSE streamer
        
        Args:
            sse_send_func: Async function that yields SSE lines: async fn(sse_message: str) -> None
        """
        self.sse_send = sse_send_func
        self.buffer = ""
    
    async def stream_llm_thinking(self, agent_name: str, chunk: str):
        """
        Stream a chunk of LLM thinking to frontend
        
        Args:
            agent_name: Name of agent (e.g., "Semantic Purpose", "Code Smell")
            chunk: Text chunk from LLM
        """
        try:
            # Accumulate chunks
            self.buffer += chunk
            
            # Send in SSE format
            sse_message = f"data: {json.dumps({'status': 'llm_thinking', 'agent': agent_name, 'text': chunk})}\n\n"
            await self.sse_send(sse_message)
            
            logger.debug(f"[SSE LLM] {agent_name}: {len(chunk)} chars")
        except Exception as e:
            logger.error(f"[SSE LLM ERROR] Failed to stream {agent_name}: {e}")
    
    async def stream_llm_complete(self, agent_name: str, full_response: str):
        """
        Mark LLM response as complete
        
        Args:
            agent_name: Name of agent
            full_response: Complete response text
        """
        try:
            sse_message = f"data: {json.dumps({'status': 'llm_complete', 'agent': agent_name, 'response_length': len(full_response)})}\n\n"
            await self.sse_send(sse_message)
            logger.info(f"[SSE LLM] {agent_name} complete: {len(full_response)} chars")
        except Exception as e:
            logger.error(f"[SSE LLM ERROR] Failed to mark {agent_name} complete: {e}")
    
    async def stream_token_estimate(self, agent_name: str, tokens: int, chunk_size: Optional[int] = None):
        """
        Stream token count before LLM call starts
        
        Args:
            agent_name: Name of agent
            tokens: Estimated tokens
            chunk_size: If this is a chunked request, include chunk index
        """
        try:
            msg = {'status': 'token_estimate', 'agent': agent_name, 'tokens': tokens}
            if chunk_size:
                msg['chunk_size'] = chunk_size
            sse_message = f"data: {json.dumps(msg)}\n\n"
            await self.sse_send(sse_message)
            logger.info(f"[TOKEN ESTIMATE] {agent_name}: {tokens} tokens")
        except Exception as e:
            logger.error(f"[SSE TOKEN ERROR] Failed to stream token estimate: {e}")
    
    def get_buffer(self) -> str:
        """Get accumulated buffer and reset"""
        result = self.buffer
        self.buffer = ""
        return result

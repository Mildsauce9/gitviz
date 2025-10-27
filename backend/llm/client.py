"""LangChain-based Gemini LLM Client for code analysis with tool calling"""
import os
import json
import logging
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
import time
import asyncio

# Optional token counting support (tiktoken). Not required at runtime; fall back to heuristic.
try:
    import tiktoken
except Exception:
    tiktoken = None

from llm.schema import CodeAnalysisResponse
from llm.tools import CodeAnalysisTools

load_dotenv()
logger = logging.getLogger(__name__)


class GeminiClient:
    """LangChain-based Gemini LLM Client with tool calling capability"""
    
    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-pro", request_timeout: int = 120):
        """
        Initialize Gemini LangChain client
        
        Args:
            api_key: Google Gemini API key
            model_name: Model name to use (default: gemini-pro)
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY not provided. Set it as environment variable or pass as parameter."
            )
        
        # Initialize LangChain components when needed
        self.request_timeout = request_timeout
        self._initialize_langchain()
        self.chat_history = []

    def _estimate_tokens(self, text: str, model: Optional[str] = None) -> int:
        """
        Estimate token count for a given text. Prefer `tiktoken` when available, otherwise
        fall back to a heuristic estimate (chars/4).

        Args:
            text: text to count tokens for
            model: optional model name to pick encoding

        Returns:
            Estimated token count (int)
        """
        if not text:
            return 0

        # Prefer tiktoken if available
        if tiktoken:
            try:
                # If model provided, try to get appropriate encoding for it
                if model:
                    try:
                        enc = tiktoken.encoding_for_model(model)
                    except Exception:
                        # Fallback to a common encoding
                        enc = tiktoken.get_encoding("cl100k_base")
                else:
                    enc = tiktoken.get_encoding("cl100k_base")

                return len(enc.encode(text))
            except Exception as e:
                logger.debug(f"tiktoken failed: {e}")

        # Fallback heuristic: average 4 chars per token
        return max(1, int(len(text) / 4))
    
    def _initialize_langchain(self):
        """Initialize LangChain components"""
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            
            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-pro",
                google_api_key=self.api_key,
                streaming=True,
                temperature=0.1,
                top_p=0.95,
                top_k=40,
            )
            self.langchain_available = True
        except ImportError:
            logger.warning("LangChain not available, falling back to direct API")
            self.langchain_available = False
            # Fallback to direct API
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-pro")
            except ImportError:
                raise ValueError("Neither LangChain nor google-generativeai available")
    
    async def analyze_code(
        self, 
        code_snippet: str, 
        file_path: str, 
        language: str
    ) -> 'CodeAnalysisResponse':
        """
        Analyze code snippet and extract structural information
        
        Args:
            code_snippet: The code to analyze
            file_path: Path to the file
            language: Programming language
            
        Returns:
            CodeAnalysisResponse with extracted metadata
        """
        from llm.schema import CodeAnalysisResponse
        from llm.prompts import CODE_ANALYSIS_PROMPT
        
        prompt = CODE_ANALYSIS_PROMPT.format(
            language=language,
            file_path=file_path,
            code_snippet=code_snippet[:5000]  # Limit context
        )
        # Estimate tokens for the prompt to help debugging model timeouts/overloads
        try:
            prompt_tokens = self._estimate_tokens(prompt, model=self.model_name)
        except Exception:
            prompt_tokens = None
        logger.info(f"LLM analyze_code token_estimate={prompt_tokens} model={self.model_name} file={file_path}")
        
        # Perform the call with simple retry/backoff and timing so we can surface slow/503 issues
        max_attempts = 3
        backoff_base = 2
        last_exception = None

        for attempt in range(1, max_attempts + 1):
            start_ts = time.time()
            try:
                logger.info(f"LLM analyze_code attempt={attempt} file={file_path} lang={language}")
                if self.langchain_available:
                    # Use LangChain
                    response = self.llm.invoke([{"type": "text", "text": prompt}])
                    response_text = getattr(response, 'content', str(response))
                else:
                    # Fallback to direct API
                    response = self.model.generate_content(prompt)
                    response_text = getattr(response, 'text', str(response))

                elapsed = time.time() - start_ts
                logger.info(f"LLM analyze_code success file={file_path} elapsed={elapsed:.2f}s")

                # Parse JSON response
                analysis_data = json.loads(response_text)
                return CodeAnalysisResponse(**analysis_data)

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response as JSON: {e}")
                logger.debug(f"LLM raw response (first 1000 chars): {response_text[:1000] if 'response_text' in locals() else 'N/A'}")
                return CodeAnalysisResponse()
            except Exception as e:
                last_exception = e
                elapsed = time.time() - start_ts
                logger.warning(f"LLM analyze_code attempt={attempt} failed file={file_path} elapsed={elapsed:.2f}s error={type(e).__name__}: {e}")

                # If it looks like a transient service error (503/Timeout/DeadlineExceeded), back off and retry
                err_str = str(e).lower()
                if attempt < max_attempts and ("503" in err_str or "timeout" in err_str or "deadlineexceeded" in err_str or "overloaded" in err_str):
                    sleep_for = backoff_base ** attempt
                    logger.info(f"Transient LLM error detected, sleeping {sleep_for}s before retry")
                    await asyncio.sleep(sleep_for)
                    continue
                else:
                    logger.error(f"Non-retriable LLM error or max attempts reached: {e}")
                    return CodeAnalysisResponse()

        logger.error(f"LLM analyze_code failed after {max_attempts} attempts: {last_exception}")
        return CodeAnalysisResponse()
    
    async def chat_completion(
        self, 
        messages: List[Dict[str, str]], 
        response_format: Optional[Dict] = None,
        stream_callback: Optional[callable] = None
    ) -> str:
        """
        Generic chat completion method for compatibility
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            response_format: Optional format specification
            stream_callback: Optional callback for streaming responses (if supported)
            
        Returns:
            Response text from the model
        """
        # Add basic retry/backoff and timing here as well
        max_attempts = 3
        backoff_base = 2
        last_exception = None

        from langchain_core.messages import HumanMessage, AIMessage

        # Estimate tokens for the whole message batch for debugging
        try:
            total_msg_tokens = sum(self._estimate_tokens(msg.get('content', ''), model=self.model_name) for msg in messages)
        except Exception:
            total_msg_tokens = None
        logger.info(f"LLM chat_completion token_estimate={total_msg_tokens} model={self.model_name} messages={len(messages)}")
        
        # Log the token estimate LOUDLY so it shows up
        print(f"[TOKEN DEBUG] chat_completion token_estimate={total_msg_tokens} model={self.model_name} messages={len(messages)}")

        # Convert to LangChain messages
        lc_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user":
                lc_messages.append(HumanMessage(content=content))
            else:
                lc_messages.append(AIMessage(content=content))

        for attempt in range(1, max_attempts + 1):
            start_ts = time.time()
            try:
                logger.info(f"LLM chat_completion attempt={attempt} messages={len(messages)} stream={bool(stream_callback)}")

                if self.langchain_available:
                    # Check if streaming is requested
                    if stream_callback:
                        logger.info("Using LLM streaming mode")
                        response_text = ""
                        try:
                            for chunk in self.llm.stream(lc_messages):
                                content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                                response_text += content
                                # Call the callback with the chunk (handle both sync and async)
                                try:
                                    import inspect
                                    if inspect.iscoroutinefunction(stream_callback):
                                        await stream_callback(content)
                                    else:
                                        stream_callback(content)
                                except Exception as cb_err:
                                    logger.debug(f"stream_callback error: {cb_err}")
                        except Exception as stream_err:
                            logger.warning(f"Streaming failed, falling back to regular mode: {stream_err}")
                            response = self.llm.invoke(lc_messages)
                            response_text = getattr(response, 'content', str(response))
                        elapsed = time.time() - start_ts
                        logger.info(f"LLM chat_completion success elapsed={elapsed:.2f}s")
                        return response_text
                    else:
                        response = self.llm.invoke(lc_messages)
                        elapsed = time.time() - start_ts
                        logger.info(f"LLM chat_completion success elapsed={elapsed:.2f}s")
                        return getattr(response, 'content', str(response))
                else:
                    # Fallback to direct API
                    prompt_text = ""
                    for msg in messages:
                        role = msg.get("role", "user")
                        content = msg.get("content", "")
                        prompt_text += f"{role.upper()}: {content}\n\n"

                    # Estimate tokens for fallback prompt
                    try:
                        fallback_prompt_tokens = self._estimate_tokens(prompt_text, model=self.model_name)
                    except Exception:
                        fallback_prompt_tokens = None
                    logger.info(f"LLM direct API prompt token_estimate={fallback_prompt_tokens} model={self.model_name}")

                    response = self.model.generate_content(prompt_text)
                    elapsed = time.time() - start_ts
                    logger.info(f"LLM direct API chat_completion elapsed={elapsed:.2f}s")
                    return getattr(response, 'text', str(response))

            except Exception as e:
                last_exception = e
                elapsed = time.time() - start_ts
                logger.warning(f"LLM chat_completion attempt={attempt} failed elapsed={elapsed:.2f}s error={type(e).__name__}: {e}")
                err_str = str(e).lower()
                if attempt < max_attempts and ("503" in err_str or "timeout" in err_str or "deadlineexceeded" in err_str or "overloaded" in err_str):
                    sleep_for = backoff_base ** attempt
                    logger.info(f"Transient LLM error detected, sleeping {sleep_for}s before retry")
                    await asyncio.sleep(sleep_for)
                    continue
                else:
                    logger.error(f"Non-retriable LLM error or max attempts reached: {e}")
                    raise

        logger.error(f"LLM chat_completion failed after {max_attempts} attempts: {last_exception}")
        raise last_exception
    
    def add_to_history(self, role: str, content: str) -> None:
        """Add message to chat history"""
        self.chat_history.append({"role": role, "content": content})
    
    def clear_history(self) -> None:
        """Clear chat history"""
        self.chat_history = []
    
    def get_tools(self) -> List[Dict[str, Any]]:
        """
        Get available tools for the LLM
        
        Returns:
            List of tool definitions
        """
        return CodeAnalysisTools.create_tool_definitions()
    
    async def call_tool(self, tool_name: str, **kwargs) -> Dict[str, Any]:
        """
        Execute a tool by name
        
        Args:
            tool_name: Name of the tool to call
            **kwargs: Tool arguments
            
        Returns:
            Tool execution result
        """
        tools_map = {
            "analyze_code_structure": CodeAnalysisTools.analyze_code_structure,
            "extract_imports": CodeAnalysisTools.extract_imports,
            "build_call_graph": CodeAnalysisTools.build_call_graph,
            "trace_execution_flow": CodeAnalysisTools.trace_execution_flow,
        }
        
        if tool_name not in tools_map:
            logger.error(f"Unknown tool: {tool_name}")
            return {"error": f"Unknown tool: {tool_name}"}
        
        try:
            tool = tools_map[tool_name]
            result = tool(**kwargs)
            return result
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}")
            return {"error": str(e), "tool": tool_name}
    
    async def process_with_tools(
        self, 
        prompt: str,
        max_iterations: int = 5
    ) -> str:
        """
        Process a request with tool calling support
        
        Args:
            prompt: User prompt
            max_iterations: Maximum tool calling iterations
            
        Returns:
            Final response text
        """
        messages = [{"role": "user", "content": prompt}]
        
        for iteration in range(max_iterations):
            try:
                # Get response from LLM
                response = await self.chat_completion(messages)
                
                # Check if response contains tool calls (simplified detection)
                if "TOOL_CALL:" in response:
                    # Parse tool call
                    parts = response.split("TOOL_CALL:")
                    main_response = parts[0]
                    
                    # Add to history
                    messages.append({"role": "assistant", "content": response})
                    self.add_to_history("assistant", response)
                    
                    # Parse tool calls from remaining parts
                    for tool_part in parts[1:]:
                        try:
                            tool_data = json.loads(tool_part.strip())
                            tool_name = tool_data.get("name")
                            tool_args = tool_data.get("args", {})
                            
                            # Execute tool
                            tool_result = await self.call_tool(tool_name, **tool_args)
                            
                            # Add tool result to conversation
                            tool_message = {
                                "role": "user",
                                "content": f"Tool result for {tool_name}: {json.dumps(tool_result)}"
                            }
                            messages.append(tool_message)
                            self.add_to_history("user", tool_message["content"])
                            
                        except json.JSONDecodeError:
                            logger.warning(f"Could not parse tool call in iteration {iteration}")
                else:
                    # No tool calls, return response
                    messages.append({"role": "assistant", "content": response})
                    self.add_to_history("assistant", response)
                    return response
                    
            except Exception as e:
                logger.error(f"Error in tool processing iteration {iteration}: {e}")
                return f"Error: {str(e)}"
        
        return "Max iterations reached without final response"


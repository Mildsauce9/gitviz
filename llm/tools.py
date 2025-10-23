"""LangChain tools for code analysis and repository processing"""
import json
import logging
from typing import Dict, List, Any, Callable, Optional
from functools import wraps

logger = logging.getLogger(__name__)


class CodeAnalysisTools:
    """Collection of tools for code analysis using LangChain"""
    
    @staticmethod
    def create_tool_definitions() -> List[Dict[str, Any]]:
        """
        Create tool definitions compatible with LangChain tool calling
        
        Returns:
            List of tool definitions
        """
        tools = [
            {
                "name": "analyze_code_structure",
                "description": "Analyzes code and extracts functions, classes, and dependencies",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code_snippet": {
                            "type": "string",
                            "description": "The code to analyze"
                        },
                        "language": {
                            "type": "string",
                            "description": "Programming language (python, javascript, etc)"
                        }
                    },
                    "required": ["code_snippet", "language"]
                }
            },
            {
                "name": "extract_imports",
                "description": "Extracts import statements and dependencies from code",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code_snippet": {
                            "type": "string",
                            "description": "The code to analyze"
                        }
                    },
                    "required": ["code_snippet"]
                }
            },
            {
                "name": "build_call_graph",
                "description": "Builds a call graph showing function relationships",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "functions_data": {
                            "type": "array",
                            "description": "List of function data with calls"
                        }
                    },
                    "required": ["functions_data"]
                }
            },
            {
                "name": "trace_execution_flow",
                "description": "Traces execution flow from entry points",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "entry_point": {
                            "type": "string",
                            "description": "Starting function for execution trace"
                        },
                        "call_graph": {
                            "type": "object",
                            "description": "Call graph mapping"
                        }
                    },
                    "required": ["entry_point", "call_graph"]
                }
            }
        ]
        return tools
    
    @staticmethod
    def analyze_code_structure(code_snippet: str, language: str) -> Dict[str, Any]:
        """
        Analyze code structure and extract metadata
        
        Args:
            code_snippet: Code to analyze
            language: Programming language
            
        Returns:
            Dictionary with functions, classes, dependencies
        """
        logger.info(f"Analyzing {language} code structure")
        
        # This would be implemented with actual parsing logic or LLM calls
        return {
            "functions": [],
            "classes": [],
            "dependencies": {"imports": [], "from_imports": []},
            "summary": f"Analysis of {language} code"
        }
    
    @staticmethod
    def extract_imports(code_snippet: str) -> Dict[str, List[str]]:
        """
        Extract import statements from code
        
        Args:
            code_snippet: Code to analyze
            
        Returns:
            Dictionary with imports and from_imports
        """
        logger.info("Extracting imports")
        
        return {
            "imports": [],
            "from_imports": []
        }
    
    @staticmethod
    def build_call_graph(functions_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Build a call graph from function data
        
        Args:
            functions_data: List of function metadata
            
        Returns:
            Call graph dictionary
        """
        logger.info("Building call graph")
        
        call_graph = {}
        
        for func in functions_data:
            func_name = func.get("name", "")
            if func_name not in call_graph:
                call_graph[func_name] = {
                    "calls": func.get("calls", []),
                    "called_by": []
                }
        
        # Build called_by relationships
        for func_name, func_info in call_graph.items():
            for called in func_info["calls"]:
                if called in call_graph:
                    call_graph[called]["called_by"].append(func_name)
        
        return call_graph
    
    @staticmethod
    def trace_execution_flow(
        entry_point: str, 
        call_graph: Dict[str, Any],
        max_depth: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Trace execution flow from an entry point
        
        Args:
            entry_point: Starting function
            call_graph: Call graph mapping
            max_depth: Maximum recursion depth
            
        Returns:
            List of execution steps
        """
        logger.info(f"Tracing execution from {entry_point}")
        
        execution_path = []
        visited = set()
        
        def dfs(func: str, depth: int):
            if func in visited or depth > max_depth:
                return
            
            visited.add(func)
            execution_path.append({
                "step": len(execution_path) + 1,
                "function": func,
                "depth": depth
            })
            
            if func in call_graph:
                for called in call_graph[func].get("calls", []):
                    dfs(called, depth + 1)
        
        if entry_point in call_graph:
            dfs(entry_point, 0)
        
        return execution_path


class LangChainToolAdapter:
    """Adapter to convert CodeAnalysisTools to LangChain format"""
    
    @staticmethod
    def get_langchain_tools():
        """
        Get tools in LangChain compatible format
        
        Returns:
            List of LangChain Tool objects
        """
        try:
            from langchain.tools import tool
            
            @tool
            def analyze_code_structure(code_snippet: str, language: str) -> Dict[str, Any]:
                """Analyzes code and extracts functions, classes, and dependencies"""
                return CodeAnalysisTools.analyze_code_structure(code_snippet, language)
            
            @tool
            def extract_imports(code_snippet: str) -> Dict[str, List[str]]:
                """Extracts import statements and dependencies from code"""
                return CodeAnalysisTools.extract_imports(code_snippet)
            
            @tool
            def build_call_graph(functions_data: List[Dict[str, Any]]) -> Dict[str, Any]:
                """Builds a call graph showing function relationships"""
                return CodeAnalysisTools.build_call_graph(functions_data)
            
            @tool
            def trace_execution_flow(entry_point: str, call_graph: Dict[str, Any]) -> List[Dict[str, Any]]:
                """Traces execution flow from entry points"""
                return CodeAnalysisTools.trace_execution_flow(entry_point, call_graph)
            
            return [
                analyze_code_structure,
                extract_imports,
                build_call_graph,
                trace_execution_flow
            ]
        except ImportError:
            logger.warning("LangChain not available")
            return []


def tool_error_handler(func: Callable) -> Callable:
    """Decorator to handle tool errors gracefully"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Tool error in {func.__name__}: {e}")
            return {
                "error": str(e),
                "function": func.__name__,
                "status": "failed"
            }
    return wrapper

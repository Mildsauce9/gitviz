"""
ParseAst: AST Analysis and Metadata Extraction
Deterministic parsing tool for converting code repositories into structured JSON metadata
Uses Python AST for native Python files and LLM fallback for other languages
"""

import ast
import asyncio
import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, asdict, field
from enum import Enum
import tqdm

logger = logging.getLogger(__name__)


# Enums for classification
class ParameterKind(Enum):
    """Parameter type classification"""
    POSITIONAL = "positional"
    KEYWORD = "keyword"
    VAR_POSITIONAL = "var_positional"
    VAR_KEYWORD = "var_keyword"
    KEYWORD_ONLY = "keyword_only"


class FunctionType(Enum):
    """Function classification"""
    REGULAR = "regular"
    ASYNC = "async"
    GENERATOR = "generator"
    LAMBDA = "lambda"
    COROUTINE = "coroutine"


class FlowType(Enum):
    """Data flow type classification"""
    PARAMETER = "parameter"
    RETURN = "return"
    ASSIGNMENT = "assignment"
    METHOD_CALL = "method_call"
    ATTRIBUTE_ACCESS = "attribute_access"


# Enhanced Metadata Classes
@dataclass
class ParameterMetadata:
    """Detailed parameter information"""
    name: str
    type_hint: Optional[str] = None
    default_value: Optional[str] = None
    kind: str = "positional"
    annotation: Optional[str] = None


@dataclass
class MethodMetadata:
    """Class method information"""
    name: str
    params: List[ParameterMetadata] = field(default_factory=list)
    returns: Optional[str] = None
    is_classmethod: bool = False
    is_staticmethod: bool = False
    is_property: bool = False
    visibility: str = "public"  # public, protected, private
    decorators: List[str] = field(default_factory=list)
    line_start: int = 0
    line_end: int = 0


@dataclass
class AttributeMetadata:
    """Class attribute information"""
    name: str
    type_hint: Optional[str] = None
    default_value: Optional[str] = None
    visibility: str = "public"
    is_class_var: bool = False


@dataclass
class ComplexityMetrics:
    """Code complexity measurements"""
    cyclomatic_complexity: int = 1
    lines_of_code: int = 0
    nesting_depth: int = 0
    branch_count: int = 0
    parameter_count: int = 0


@dataclass
class ExceptionInfo:
    """Exception handling information"""
    exception_type: str
    handler_function: str
    line_number: int


@dataclass
class CallGraphNode:
    """Enhanced call graph node with context"""
    function_name: str
    calls: List[Dict[str, Any]] = field(default_factory=list)  # {name, type, line, params}
    called_by: List[Dict[str, Any]] = field(default_factory=list)  # {name, file, line}
    defined_in: str = ""
    call_count: int = 0
    is_recursive: bool = False
    cycles: List[List[str]] = field(default_factory=list)


@dataclass
class ExecutionStep:
    """Step in execution flow"""
    step: int
    function: str
    file: str
    depth: int
    branches: List[str] = field(default_factory=list)
    data_passed: List[str] = field(default_factory=list)


@dataclass
class ExecutionFlow:
    """Complete execution flow trace"""
    entry_point: str
    execution_path: List[ExecutionStep] = field(default_factory=list)
    depth: int = 0
    branches: int = 0
    loops_detected: bool = False
    recursion_detected: bool = False


@dataclass
class DataFlow:
    """Data flow tracking"""
    source: str  # function/variable
    target: str  # function/variable
    operation: str
    flow_type: str
    line_number: int = 0


@dataclass
class IOOperation:
    """I/O operation information"""
    operation_type: str  # read, write, network
    target: str
    line_number: int
    context: str


@dataclass
class ImportInfo:
    """Enhanced import information"""
    name: str
    alias: Optional[str] = None
    used_by: List[str] = field(default_factory=list)
    source: str = ""
    import_type: str = "regular"  # regular, from, relative


@dataclass
class EnhancedFunctionMetadata:
    """Enhanced function metadata with all gap fixes"""
    name: str
    params: List[ParameterMetadata] = field(default_factory=list)
    returns: Optional[str] = None
    calls: List[Dict[str, Any]] = field(default_factory=list)
    called_by: List[Dict[str, Any]] = field(default_factory=list)
    line_start: int = 0
    line_end: int = 0
    complexity: ComplexityMetrics = field(default_factory=ComplexityMetrics)
    exceptions: List[ExceptionInfo] = field(default_factory=list)
    io_operations: List[IOOperation] = field(default_factory=list)
    decorators: List[str] = field(default_factory=list)
    function_type: str = "regular"
    is_recursive: bool = False
    recursion_depth: int = 0
    is_generator: bool = False
    is_async: bool = False
    docstring: Optional[str] = None
    test_coverage: bool = False


@dataclass
class EnhancedClassMetadata:
    """Enhanced class metadata"""
    name: str
    methods: List[MethodMetadata] = field(default_factory=list)
    attributes: List[AttributeMetadata] = field(default_factory=list)
    inherits: List[str] = field(default_factory=list)
    is_abstract: bool = False
    is_dataclass: bool = False
    decorators: List[str] = field(default_factory=list)
    base_classes: List[str] = field(default_factory=list)
    line_start: int = 0
    line_end: int = 0


@dataclass
class ModuleStructure:
    """Module/file structure information"""
    path: str
    classes: Dict[str, List[str]] = field(default_factory=dict)  # class -> methods
    functions: List[str] = field(default_factory=list)
    imports: List[ImportInfo] = field(default_factory=list)
    exports: List[str] = field(default_factory=list)
    submodules: List[str] = field(default_factory=list)


@dataclass
class FileMetadata:
    """File-level metadata with enhanced information"""
    path: str
    type: str
    size_bytes: int
    dependencies: List[ImportInfo] = field(default_factory=list)
    classes: List[EnhancedClassMetadata] = field(default_factory=list)
    functions: List[EnhancedFunctionMetadata] = field(default_factory=list)
    flow: Dict[str, Any] = field(default_factory=dict)
    module_structure: Optional[ModuleStructure] = None
    data_flows: List[DataFlow] = field(default_factory=list)
    cyclomatic_complexity: int = 0
    test_coverage_percentage: float = 0.0
    imports_with_usage: Dict[str, List[str]] = field(default_factory=dict)


class ParseAst:
    """
    Deterministic AST parser tool for extracting structural metadata from code repositories.
    Performs pure parsing without LLM analysis - converts code into structured metadata.
    """
    
    def __init__(self, llm_client, tools: Dict):
        self.llm = llm_client
        self.tools = tools
        self.function_call_graph = {}
        self.github_reader = tools.get('github_reader')
    
    @staticmethod
    def remove_markdown_formatting(text: str) -> str:
        """
        Remove markdown code block formatting from text.
        Handles various markdown formats like ```json, ```python, ```javascript, etc.
        
        Args:
            text: Text that may contain markdown formatting
            
        Returns:
            Clean text without markdown formatting
        """
        if not text:
            return text
        
        # Remove markdown code blocks (```language...```)
        # Pattern matches: ```language\n...``` or ```\n...```
        import re
        
        # Remove opening markdown with language specifier
        text = re.sub(r'^```[\w]*\n?', '', text.strip())
        
        # Remove closing markdown
        text = re.sub(r'\n?```$', '', text.strip())
        
        # Remove inline code backticks if they wrap the entire content
        if text.startswith('`') and text.endswith('`') and text.count('`') == 2:
            text = text[1:-1]
        
        return text.strip()
    
    @staticmethod
    def validate_and_clean_json_response(response: str) -> str:
        """
        Validate and clean JSON response from LLM by removing markdown formatting.
        
        Args:
            response: Response text from LLM that should contain JSON
            
        Returns:
            Clean JSON string
            
        Raises:
            json.JSONDecodeError: If the cleaned text is not valid JSON
        """
        if not response:
            raise json.JSONDecodeError("Empty response", "", 0)
        
        # Remove markdown formatting
        cleaned = ParseAst.remove_markdown_formatting(response)
        
        # Validate it's valid JSON by attempting to parse
        try:
            json.loads(cleaned)
            return cleaned
        except json.JSONDecodeError as e:
            # Log the error with context
            logger.error(f"Invalid JSON after cleaning markdown: {e}")
            logger.error(f"Cleaned text (first 500 chars): {cleaned[:500]}")
            raise
        
    async def analyze_repository(
        self, 
        repo_url: str, 
        entry_points: List[str] = None,
        progress_callback: Optional[callable] = None
    ) -> Dict:
        """
        Main entry point: analyze entire repository from GitHub
        
        Args:
            repo_url: GitHub repository URL or owner/repo format
            entry_points: List of main entry point files
            progress_callback: Optional callback function(current, total, file_path) for progress updates
            
        Returns:
            Dictionary with repository metadata and analysis
        """
        if entry_points is None:
            entry_points = ["main.py", "app.py", "index.py", "index.js"]
        
        # Store callback for use in _analyze_file when LLM fallback is needed
        self.progress_callback = progress_callback
        
        try:
            # Connect to GitHub repository
            self.github_reader.connect_to_repo(repo_url)
            repo_info = self.github_reader.get_repo_info()
            logger.info(f"Starting analysis of repository: {repo_info['name']}")
            
            # Discover all code files
            files_to_analyze = await self.github_reader.list_files()
            total_files = len(files_to_analyze)
            logger.info(f"Found {total_files} code files to analyze")
            
            # Send initial progress message with total count (like tqdm setup)
            initial_message = f"Starting to parse repository: 0/{total_files}"
            logger.info(initial_message)
            if progress_callback:
                try:
                    progress_callback(0, total_files, "", initial_message)
                except Exception as cb_err:
                    logger.warning(f"Progress callback error: {cb_err}")
            
            # Parse all files
            file_metadata_list = []
            for idx, file_path in tqdm.tqdm(enumerate(files_to_analyze, 1), total=total_files, desc="Parsing files"):
                # Format progress message for frontend consumption (like tqdm: current/total)
                progress_message = f"Parsing {file_path} ({idx}/{total_files})"
                logger.info(progress_message)
                
                # Call progress callback if provided
                if progress_callback:
                    try:
                        progress_callback(idx, total_files, file_path, progress_message)
                    except Exception as cb_err:
                        logger.warning(f"Progress callback error: {cb_err}")
                
                # Yield control to event loop for SSE streaming
                await asyncio.sleep(0)
                
                metadata = await self._analyze_file(file_path)
                if metadata:
                    file_metadata_list.append(metadata)
            
            # Build call graph across all files
            call_graph = await self._build_cross_file_call_graph(file_metadata_list)
            
            # Validate call graph
            self._validate_call_graph(call_graph, file_metadata_list)
            
            # Identify execution flows from entry points
            flows = await self._trace_execution_flows(entry_points, call_graph)
            
            return {
                "repository": {
                    "url": repo_url,
                    "name": repo_info.get('name'),
                    "entry_points": entry_points,
                    "total_files": len(file_metadata_list),
                    "description": repo_info.get('description'),
                    "language": repo_info.get('language')
                },
                "files": [asdict(f) for f in file_metadata_list],
                "call_graph": call_graph,
                "execution_flows": flows
            }
        except Exception as e:
            logger.error(f"Error analyzing repository: {e}")
            raise
    
    async def _analyze_file(self, file_path: str) -> Optional[FileMetadata]:
        """
        Analyze a single file using AST parsing (for Python) or LLM fallback
        
        Args:
            file_path: Path to the file in the repository
            
        Returns:
            FileMetadata object or None if analysis fails
        """
        # Skip certain non-code files
        skip_patterns = [
            '.json', '.yaml', '.yml', '.toml', '.cfg', '.conf', '.ini',
            '.txt', '.md', '.rst', '.csv', '.xml', '.html', '.css',
            'LICENSE', 'README', '.gitignore', '.dockerignore'
        ]
        
        # Check if file should be skipped
        for pattern in skip_patterns:
            if file_path.endswith(pattern) or file_path.endswith(pattern.upper()):
                logger.debug(f"Skipping non-code file: {file_path}")
                return None
        
        # Tool call: read file from GitHub
        try:
            content = await self.github_reader.read(file_path)
        except Exception as e:
            logger.warning(f"Could not read {file_path}: {e}")
            return None
        
        if not content:
            return None
        
        # Tool call: detect language
        try:
            language = await self.tools['language_detector'].detect(file_path)
        except Exception as e:
            logger.warning(f"Could not detect language for {file_path}: {e}")
            language = "unknown"
        
        if language == "python":
            # Parse Python file with AST
            try:
                tree = ast.parse(content)
            except SyntaxError as e:
                logger.warning(f"Syntax error in {file_path}: {e}")
                return None
            
            # Extract components
            classes = self._extract_classes(tree)
            functions = self._extract_functions(tree)
            dependencies = self._extract_dependencies(tree)
            
            # Build local flow
            flow = self._build_file_flow(functions)
            
            return FileMetadata(
                path=file_path,
                type="module",
                size_bytes=len(content),
                dependencies=dependencies,
                classes=classes,
                functions=functions,
                flow=flow
            )
        elif language == "unknown":
            # Skip unknown language files
            logger.debug(f"Skipping file with unknown language: {file_path}")
            return None
        else:
            # Use LLM for non-Python languages - notify via callback
            logger.debug(f"Using LLM fallback for {file_path} ({language})")
            if hasattr(self, 'progress_callback') and self.progress_callback:
                try:
                    self.progress_callback(
                        current=0,
                        total=0,
                        file_path=file_path,
                        message=f"⚡ Using LLM for {file_path} ({language})"
                    )
                except Exception as e:
                    logger.warning(f"Progress callback error for LLM fallback: {e}")
            
            return await self._llm_fallback_parse(file_path, content, language)
    
    def _extract_classes(self, tree: ast.AST) -> List[EnhancedClassMetadata]:
        """Extract class definitions from AST"""
        classes = []
        try:
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    try:
                        methods = self._extract_methods(node)
                        bases = [self._get_name(b) for b in node.bases]
                        attributes = self._extract_class_attributes(node)
                        decorators = [self._get_decorator_name(d) for d in node.decorator_list]
                        
                        # Check for abstract base class patterns
                        is_abstract = any(
                            'ABC' in base for base in bases
                        ) or any(
                            'abstractmethod' in dec for dec in decorators
                        )
                        
                        # Check for dataclass decorator
                        is_dataclass = any(
                            'dataclass' in dec for dec in decorators
                        )
                        
                        class_meta = EnhancedClassMetadata(
                            name=node.name,
                            methods=methods,
                            inherits=bases,
                            attributes=attributes,
                            decorators=decorators,
                            base_classes=bases,
                            is_abstract=is_abstract,
                            is_dataclass=is_dataclass,
                            line_start=node.lineno,
                            line_end=node.end_lineno or node.lineno
                        )
                        classes.append(class_meta)
                        logger.debug(f"Extracted class: {node.name} with {len(methods)} methods")
                    except Exception as e:
                        logger.warning(f"Error extracting class {node.name}: {e}")
                        continue
        except Exception as e:
            logger.error(f"Error in _extract_classes: {e}")
        
        logger.info(f"Total classes extracted: {len(classes)}")
        return classes
    
    def _extract_functions(self, tree: ast.AST) -> List[EnhancedFunctionMetadata]:
        """Extract function definitions and their call relationships"""
        functions = []
        
        try:
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    try:
                        # Get parameters with full metadata
                        params = self._extract_parameters(node)
                        
                        # Get return type if annotated
                        returns = self._get_return_annotation(node)
                        
                        # Find function calls within this function
                        calls = self._find_function_calls_with_context(node)
                        
                        # Extract decorators
                        decorators = [self._get_decorator_name(d) for d in node.decorator_list]
                        
                        # Calculate complexity
                        complexity = self._calculate_complexity(node)
                        
                        # Find exceptions
                        exceptions = self._find_exceptions(node)
                        
                        # Find I/O operations
                        io_ops = self._find_io_operations(node)
                        
                        # Check for recursion
                        is_recursive = node.name in [c.get('name') for c in calls]
                        
                        # Get docstring
                        docstring = ast.get_docstring(node)
                        
                        # Determine function type
                        func_type = "async" if isinstance(node, ast.AsyncFunctionDef) else "regular"
                        is_generator = self._is_generator(node)
                        if is_generator:
                            func_type = "generator"
                        
                        func_meta = EnhancedFunctionMetadata(
                            name=node.name,
                            params=params,
                            returns=returns,
                            calls=calls,
                            called_by=[],  # Will be filled in call graph phase
                            line_start=node.lineno,
                            line_end=node.end_lineno or node.lineno,
                            complexity=complexity,
                            exceptions=exceptions,
                            io_operations=io_ops,
                            decorators=decorators,
                            function_type=func_type,
                            is_recursive=is_recursive,
                            is_generator=is_generator,
                            is_async=isinstance(node, ast.AsyncFunctionDef),
                            docstring=docstring
                        )
                        functions.append(func_meta)
                        logger.debug(f"Extracted function: {node.name} with {len(calls)} calls")
                    except Exception as e:
                        logger.warning(f"Error extracting function {node.name}: {e}")
                        continue
        except Exception as e:
            logger.error(f"Error in _extract_functions: {e}")
        
        logger.info(f"Total functions extracted: {len(functions)}")
        return functions
    
    def _extract_dependencies(self, tree: ast.AST) -> List[ImportInfo]:
        """Extract import statements with usage tracking (Gap #4)"""
        imports = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(ImportInfo(
                        name=alias.name,
                        alias=alias.asname,
                        import_type="regular"
                    ))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    full_name = f"{module}.{alias.name}" if module else alias.name
                    imports.append(ImportInfo(
                        name=full_name,
                        alias=alias.asname,
                        import_type="from",
                        source=module
                    ))
        
        return imports
    
    def _find_function_calls(self, func_node: ast.FunctionDef) -> List[str]:
        """Find all function calls within a function (legacy - use _find_function_calls_with_context for new code)"""
        calls = []
        for node in ast.walk(func_node):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    calls.append(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    calls.append(node.func.attr)
        return list(set(calls))
    
    def _build_file_flow(self, functions: List[EnhancedFunctionMetadata]) -> Dict[str, Any]:
        """Build execution flow within a single file"""
        # Identify entry point (usually 'main' or first function)
        entry = next((f for f in functions if f.name == 'main'), functions[0] if functions else None)
        
        if not entry:
            return {"start": None, "execution_graph": []}
        
        # Build execution graph
        execution_graph = []
        visited = set()
        
        def trace_flow(func_name: str, step: int, path: List[str]):
            if func_name in visited or step > 20:  # Prevent infinite loops
                return
            
            visited.add(func_name)
            func = next((f for f in functions if f.name == func_name), None)
            
            if func:
                call_names = [c.get('name') for c in func.calls if isinstance(c, dict) and 'name' in c]
                execution_graph.append({
                    "step": step,
                    "function": func_name,
                    "next": call_names,
                    "data_passed": [f"result_from_{func_name}"],
                    "complexity": func.complexity.cyclomatic_complexity
                })
                
                for called in call_names:
                    trace_flow(called, step + 1, path + [func_name])
        
        trace_flow(entry.name, 1, [])
        
        return {
            "start": entry.name,
            "execution_graph": execution_graph
        }
    
    async def _build_cross_file_call_graph(self, files: List[FileMetadata]) -> Dict:
        """Build call graph across all files with enhanced context (Gap #3, #6, #7)"""
        call_graph = {}
        
        try:
            # Create function registry
            all_functions = {}
            for file_meta in files:
                for func in file_meta.functions:
                    all_functions[func.name] = {
                        "file": file_meta.path,
                        "calls": func.calls if func.calls else [],  # Ensure it's a list
                        "complexity": func.complexity.cyclomatic_complexity if func.complexity else 1,
                        "is_recursive": func.is_recursive
                    }
            
            logger.info(f"Registry contains {len(all_functions)} functions")
            
            # Build graph nodes
            for func_name, func_info in all_functions.items():
                call_graph[func_name] = CallGraphNode(
                    function_name=func_name,
                    defined_in=func_info["file"],
                    call_count=len(func_info["calls"]),
                    is_recursive=func_info.get("is_recursive", False)
                )
            
            # Fill relationships: populate calls and called_by
            for func_name, func_info in all_functions.items():
                for call_info in func_info["calls"]:
                    # Extract called function name
                    called_name = call_info.get('name') if isinstance(call_info, dict) else call_info
                    
                    if called_name in call_graph:
                        # Add to calls array
                        call_graph[func_name].calls.append(call_info)
                        
                        # Add to called_by array
                        call_graph[called_name].called_by.append({
                            "name": func_name,
                            "file": func_info["file"],
                            "line": call_info.get('line', 0) if isinstance(call_info, dict) else 0
                        })
            
            # Detect cycles
            for func_name in call_graph:
                cycles = self._detect_cycles(func_name, call_graph)
                if cycles:
                    call_graph[func_name].cycles = cycles
                    logger.debug(f"Function {func_name} has cycles: {cycles}")
            
            logger.info(f"Call graph built with {len(call_graph)} nodes")
        except Exception as e:
            logger.error(f"Error building call graph: {e}")
        
        return {k: asdict(v) for k, v in call_graph.items()}
    
    async def _trace_execution_flows(self, entry_points: List[str], call_graph: Dict) -> List[Dict]:
        """Trace execution flows from entry points"""
        flows = []
        
        if not call_graph:
            logger.warning("Call graph is empty, cannot trace execution flows")
            return flows
        
        # Convert file entry points to function entry points
        # Look for standard entry point function names
        standard_entry_functions = ['main', 'run', 'wsgi_app', 'create_app', 'app', 'application', 'handler']
        function_entry_points = []
        
        # First try to find standard entry functions
        for func_name in standard_entry_functions:
            if func_name in call_graph:
                function_entry_points.append(func_name)
                logger.info(f"Found entry function: {func_name}")
        
        # If no standard entry functions found, use functions that are not called by anything
        if not function_entry_points:
            logger.debug("No standard entry functions found, looking for uncalled functions")
            uncalled_functions = []
            all_called = set()
            
            # Collect all functions that are called
            for func_name in call_graph:
                calls = call_graph[func_name].get('calls', []) if isinstance(call_graph[func_name], dict) else []
                for call_info in calls:
                    called = call_info.get('name') if isinstance(call_info, dict) else call_info
                    if called:
                        all_called.add(called)
            
            # Find functions that are never called
            for func_name in call_graph:
                if func_name not in all_called:
                    uncalled_functions.append(func_name)
            
            # Prioritize uncalled functions that have public names (not starting with _)
            function_entry_points = [f for f in uncalled_functions if not f.startswith('_')][:5]
            
            if not function_entry_points:
                function_entry_points = uncalled_functions[:5]
        
        logger.info(f"Entry points for tracing: {function_entry_points}")
        
        # Trace from each entry point
        for entry_func in function_entry_points[:3]:  # Limit to 3 entry points
            if entry_func not in call_graph:
                logger.warning(f"Entry function {entry_func} not in call graph")
                continue
            
            try:
                flow = {
                    "entry_point": entry_func,
                    "execution_path": [],
                    "depth": 0
                }
                
                visited = set()
                
                def dfs(func: str, depth: int, path: List[str]):
                    """Depth-first search to trace execution"""
                    if func in visited or depth > 10:  # Prevent infinite loops
                        return
                    
                    visited.add(func)
                    
                    # Get function info from call graph
                    func_data = call_graph.get(func)
                    if not func_data:
                        return
                    
                    # Extract defined_in file path
                    defined_in = func_data.get('defined_in', 'unknown') if isinstance(func_data, dict) else 'unknown'
                    
                    flow["execution_path"].append({
                        "step": len(flow["execution_path"]) + 1,
                        "function": func,
                        "depth": depth,
                        "file": defined_in
                    })
                    
                    # Get calls from this function
                    calls = func_data.get('calls', []) if isinstance(func_data, dict) else []
                    for call_info in calls:
                        # Extract called function name
                        called = call_info.get('name') if isinstance(call_info, dict) else call_info
                        if called and called in call_graph:
                            dfs(called, depth + 1, path + [func])
                
                dfs(entry_func, 0, [])
                flow["depth"] = max(step["depth"] for step in flow["execution_path"]) if flow["execution_path"] else 0
                flows.append(flow)
                logger.info(f"Traced execution flow from {entry_func}: {len(flow['execution_path'])} steps, depth={flow['depth']}")
            except Exception as e:
                logger.error(f"Error tracing execution from {entry_func}: {e}")
                continue
        
        logger.info(f"Total execution flows traced: {len(flows)}")
        return flows
    
    async def _llm_fallback_parse(self, file_path: str, content: str, language: str) -> Optional[FileMetadata]:
        """Use LLM to parse non-Python files"""
        prompt = f"""
        Analyze this {language} file and extract:
        1. Functions/methods with their parameters
        2. Classes with their methods
        3. Import/dependency statements
        4. Function call relationships
        
        File: {file_path}
        
        Code:
        ```{language}
        {content[:3000]}
        ```
        
        Return JSON matching this schema:
        {{
          "functions": [{{"name": "...", "params": [...], "calls": [...]}}],
          "classes": [{{"name": "...", "methods": [...]}}],
          "dependencies": {{"imports": [...]}}
        }}
        """
        
        try:
            logger.debug(f"[LLM FALLBACK] Starting LLM parse for {file_path} ({language})")
            response = await self.llm.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            
            logger.debug(f"[LLM FALLBACK] Received response: {response[:200] if response else 'None'}")
            
            if not response:
                logger.warning(f"[LLM FALLBACK] Empty response from LLM for {file_path}")
                return None
            
            # Parse LLM response - clean markdown first
            try:
                cleaned_response = self.validate_and_clean_json_response(response)
                analysis = json.loads(cleaned_response)
                logger.debug(f"[LLM FALLBACK] Successfully parsed JSON response")
            except json.JSONDecodeError as e:
                logger.error(f"[LLM FALLBACK] JSON decode error for {file_path}: {e}")
                logger.error(f"[LLM FALLBACK] Response was: {response[:500]}")
                return None
            
            # Convert to enhanced metadata
            functions = []
            for f in analysis.get("functions", []):
                try:
                    params = [ParameterMetadata(name=p) for p in f.get("params", [])]
                    calls = [{"name": c} for c in f.get("calls", [])]
                    functions.append(EnhancedFunctionMetadata(
                        name=f.get("name", ""),
                        params=params,
                        calls=calls
                    ))
                except Exception as func_err:
                    logger.warning(f"[LLM FALLBACK] Error parsing function {f.get('name')}: {func_err}")
                    continue
            
            classes = []
            for c in analysis.get("classes", []):
                try:
                    methods = [MethodMetadata(name=m) for m in c.get("methods", [])]
                    classes.append(EnhancedClassMetadata(
                        name=c.get("name", ""),
                        methods=methods
                    ))
                except Exception as class_err:
                    logger.warning(f"[LLM FALLBACK] Error parsing class {c.get('name')}: {class_err}")
                    continue
            
            # Convert imports to ImportInfo
            imports = []
            for imp in analysis.get("dependencies", {}).get("imports", []):
                try:
                    imports.append(ImportInfo(name=imp, import_type="regular"))
                except Exception as imp_err:
                    logger.warning(f"[LLM FALLBACK] Error parsing import {imp}: {imp_err}")
                    continue
            
            logger.info(f"[LLM FALLBACK] Successfully parsed {file_path}: {len(functions)} functions, {len(classes)} classes, {len(imports)} imports")
            
            return FileMetadata(
                path=file_path,
                type="module",
                size_bytes=len(content),
                dependencies=imports,
                classes=classes,
                functions=functions,
                flow={"start": None, "execution_graph": []}
            )
        except Exception as e:
            logger.error(f"[LLM FALLBACK] Failed to parse {file_path} ({language}): {type(e).__name__}: {e}")
            return None
    
    # ============ NEW EXTRACTION METHODS FOR GAP FIXES ============
    
    def _extract_parameters(self, func_node: ast.FunctionDef) -> List[ParameterMetadata]:
        """Extract detailed parameter information (Gap #1)"""
        params = []
        
        # Regular arguments
        for i, arg in enumerate(func_node.args.args):
            default = None
            if i >= len(func_node.args.args) - len(func_node.args.defaults):
                default_idx = i - (len(func_node.args.args) - len(func_node.args.defaults))
                default = ast.unparse(func_node.args.defaults[default_idx])
            
            params.append(ParameterMetadata(
                name=arg.arg,
                type_hint=ast.unparse(arg.annotation) if arg.annotation else None,
                default_value=default,
                kind="positional"
            ))
        
        # Varargs
        if func_node.args.vararg:
            params.append(ParameterMetadata(
                name=func_node.args.vararg.arg,
                type_hint=ast.unparse(func_node.args.vararg.annotation) if func_node.args.vararg.annotation else None,
                kind="var_positional"
            ))
        
        # Keyword-only arguments
        for kwarg in func_node.args.kwonlyargs:
            params.append(ParameterMetadata(
                name=kwarg.arg,
                type_hint=ast.unparse(kwarg.annotation) if kwarg.annotation else None,
                kind="keyword_only"
            ))
        
        # Kwargs
        if func_node.args.kwarg:
            params.append(ParameterMetadata(
                name=func_node.args.kwarg.arg,
                type_hint=ast.unparse(func_node.args.kwarg.annotation) if func_node.args.kwarg.annotation else None,
                kind="var_keyword"
            ))
        
        return params
    
    def _extract_methods(self, class_node: ast.ClassDef) -> List[MethodMetadata]:
        """Extract methods with full metadata (Gap #2)"""
        methods = []
        for node in class_node.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                is_classmethod = any(isinstance(d, ast.Name) and d.id == 'classmethod' for d in node.decorator_list)
                is_staticmethod = any(isinstance(d, ast.Name) and d.id == 'staticmethod' for d in node.decorator_list)
                is_property = any(isinstance(d, ast.Name) and d.id == 'property' for d in node.decorator_list)
                visibility = "private" if node.name.startswith("__") else ("protected" if node.name.startswith("_") else "public")
                decorators = [self._get_decorator_name(d) for d in node.decorator_list]
                
                methods.append(MethodMetadata(
                    name=node.name,
                    params=self._extract_parameters(node),
                    returns=self._get_return_annotation(node),
                    is_classmethod=is_classmethod,
                    is_staticmethod=is_staticmethod,
                    is_property=is_property,
                    visibility=visibility,
                    decorators=decorators,
                    line_start=node.lineno,
                    line_end=node.end_lineno or node.lineno
                ))
        return methods
    
    def _extract_class_attributes(self, class_node: ast.ClassDef) -> List[AttributeMetadata]:
        """Extract class attributes with metadata"""
        attributes = []
        for node in class_node.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                type_hint = ast.unparse(node.annotation) if node.annotation else None
                default = ast.unparse(node.value) if node.value else None
                is_class_var = False
                
                # Check if ClassVar
                if node.annotation:
                    ann_str = ast.unparse(node.annotation)
                    is_class_var = "ClassVar" in ann_str
                
                attributes.append(AttributeMetadata(
                    name=node.target.id,
                    type_hint=type_hint,
                    default_value=default,
                    is_class_var=is_class_var,
                    visibility="public"
                ))
        return attributes
    
    def _find_function_calls_with_context(self, func_node: ast.FunctionDef) -> List[Dict[str, Any]]:
        """Find function calls with context info (Gap #3, #4)"""
        calls = []
        seen = set()
        
        try:
            for node in ast.walk(func_node):
                if isinstance(node, ast.Call):
                    call_info = {}
                    
                    # Extract function/method name
                    if isinstance(node.func, ast.Name):
                        call_info['name'] = node.func.id
                        call_info['type'] = 'function'
                    elif isinstance(node.func, ast.Attribute):
                        call_info['name'] = node.func.attr
                        call_info['type'] = 'method'
                        if isinstance(node.func.value, ast.Name):
                            call_info['object'] = node.func.value.id
                    else:
                        continue
                    
                    # Add line number
                    call_info['line'] = node.lineno
                    
                    # Add first 3 parameters as context
                    try:
                        call_info['params'] = [ast.unparse(arg)[:50] for arg in node.args[:3]]
                    except Exception:
                        call_info['params'] = []
                    
                    # Use unique key to avoid duplicates
                    call_key = (call_info.get('name'), call_info.get('line'))
                    if call_key not in seen:
                        seen.add(call_key)
                        calls.append(call_info)
        except Exception as e:
            logger.warning(f"Error finding function calls: {e}")
        
        logger.debug(f"Found {len(calls)} function calls in {func_node.name}")
        return calls
    
    def _calculate_complexity(self, func_node: ast.FunctionDef) -> ComplexityMetrics:
        """Calculate cyclomatic complexity and other metrics (Gap #5)"""
        metrics = ComplexityMetrics()
        
        # Count branches (if, for, while, except, etc.)
        branch_count = 0
        nesting_depth = 0
        
        class ComplexityVisitor(ast.NodeVisitor):
            def visit_If(self, node):
                nonlocal branch_count
                branch_count += 1
                self.generic_visit(node)
            
            def visit_For(self, node):
                nonlocal branch_count
                branch_count += 1
                self.generic_visit(node)
            
            def visit_While(self, node):
                nonlocal branch_count
                branch_count += 1
                self.generic_visit(node)
            
            def visit_ExceptHandler(self, node):
                nonlocal branch_count
                branch_count += 1
                self.generic_visit(node)
        
        visitor = ComplexityVisitor()
        visitor.visit(func_node)
        
        # Cyclomatic complexity = 1 + branch_count
        metrics.cyclomatic_complexity = 1 + branch_count
        metrics.branch_count = branch_count
        metrics.lines_of_code = func_node.end_lineno - func_node.lineno if func_node.end_lineno else 0
        metrics.parameter_count = len(self._extract_parameters(func_node))
        
        return metrics
    
    def _find_exceptions(self, func_node: ast.FunctionDef) -> List[ExceptionInfo]:
        """Find exception handling (Gap #14)"""
        exceptions = []
        
        for node in ast.walk(func_node):
            if isinstance(node, ast.ExceptHandler):
                exc_type = ast.unparse(node.type) if node.type else "Exception"
                exceptions.append(ExceptionInfo(
                    exception_type=exc_type,
                    handler_function=func_node.name,
                    line_number=node.lineno
                ))
        
        return exceptions
    
    def _find_io_operations(self, func_node: ast.FunctionDef) -> List[IOOperation]:
        """Find I/O operations (Gap #8)"""
        io_ops = []
        
        io_functions = {'open', 'read', 'write', 'print', 'input', 'requests.get', 'requests.post'}
        
        for node in ast.walk(func_node):
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = f"{ast.unparse(node.func.value)}.{node.func.attr}"
                
                if func_name in io_functions:
                    op_type = "read" if func_name in {'read', 'input', 'requests.get'} else "write"
                    io_ops.append(IOOperation(
                        operation_type=op_type,
                        target=func_name,
                        line_number=node.lineno,
                        context=ast.unparse(node)[:50]
                    ))
        
        return io_ops
    
    def _is_generator(self, func_node: ast.FunctionDef) -> bool:
        """Check if function is a generator"""
        for node in ast.walk(func_node):
            if isinstance(node, (ast.Yield, ast.YieldFrom)):
                return True
        return False
    
    @staticmethod
    def _get_decorator_name(decorator) -> str:
        """Extract decorator name from AST node"""
        if isinstance(decorator, ast.Name):
            return decorator.id
        elif isinstance(decorator, ast.Call):
            if isinstance(decorator.func, ast.Name):
                return decorator.func.id
            elif isinstance(decorator.func, ast.Attribute):
                return decorator.func.attr
        elif isinstance(decorator, ast.Attribute):
            return decorator.attr
        return ""

    @staticmethod
    def _get_name(node) -> str:
        """Get name from AST node"""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        return ""
    
    @staticmethod
    def _get_return_annotation(node: ast.FunctionDef) -> Optional[str]:
        """Extract return type annotation"""
        if hasattr(node, 'returns') and node.returns:
            if isinstance(node.returns, ast.Name):
                return node.returns.id
            elif isinstance(node.returns, ast.Constant):
                return str(node.returns.value)
            else:
                return ast.unparse(node.returns)
        return None
    
    @staticmethod
    def _extract_attributes(class_node: ast.ClassDef) -> List[str]:
        """Extract class attributes (legacy)"""
        attributes = []
        for node in ast.walk(class_node):
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                attributes.append(node.target.id)
        return attributes
    
    def _validate_call_graph(self, call_graph: Dict, file_metadata_list: List[FileMetadata]) -> None:
        """Validate call graph data integrity and log issues"""
        try:
            logger.info("=" * 60)
            logger.info("CALL GRAPH VALIDATION REPORT")
            logger.info("=" * 60)
            
            # Count statistics
            total_functions = len(call_graph)
            functions_with_calls = 0
            functions_with_called_by = 0
            total_calls_tracked = 0
            functions_with_empty_calls = 0
            
            for func_name, func_data in call_graph.items():
                calls = func_data.get('calls', []) if isinstance(func_data, dict) else []
                called_by = func_data.get('called_by', []) if isinstance(func_data, dict) else []
                
                if calls:
                    functions_with_calls += 1
                    total_calls_tracked += len(calls)
                else:
                    functions_with_empty_calls += 1
                
                if called_by:
                    functions_with_called_by += 1
            
            logger.info(f"Total functions in call graph: {total_functions}")
            logger.info(f"Functions with calls tracked: {functions_with_calls}")
            logger.info(f"Functions with callers tracked: {functions_with_called_by}")
            logger.info(f"Total calls tracked: {total_calls_tracked}")
            logger.info(f"Functions with NO calls: {functions_with_empty_calls}")
            
            # Check file metadata
            total_files = len(file_metadata_list)
            files_with_classes = sum(1 for f in file_metadata_list if f.classes)
            files_with_functions = sum(1 for f in file_metadata_list if f.functions)
            total_classes = sum(len(f.classes) for f in file_metadata_list)
            total_functions_metadata = sum(len(f.functions) for f in file_metadata_list)
            
            logger.info(f"\nFile Metadata:")
            logger.info(f"Total files analyzed: {total_files}")
            logger.info(f"Files with classes: {files_with_classes}")
            logger.info(f"Files with functions: {files_with_functions}")
            logger.info(f"Total classes extracted: {total_classes}")
            logger.info(f"Total functions extracted: {total_functions_metadata}")
            
            # Check for mismatches
            if functions_with_empty_calls > 0:
                logger.warning(f"⚠️  {functions_with_empty_calls} functions have NO calls recorded")
            
            if total_functions == 0:
                logger.error("❌ CRITICAL: Call graph is EMPTY!")
            elif functions_with_calls == 0:
                logger.error("❌ CRITICAL: No function calls recorded despite having functions!")
            
            logger.info("=" * 60)
        except Exception as e:
            logger.error(f"Error during validation: {e}")
    
    def _detect_cycles(self, func_name: str, call_graph: Dict[str, CallGraphNode], visited: Set = None, rec_stack: Set = None) -> List[List[str]]:
        """Detect cycles in call graph (Gap #6)"""
        if visited is None:
            visited = set()
            rec_stack = set()
        
        visited.add(func_name)
        rec_stack.add(func_name)
        
        cycles = []
        
        if func_name in call_graph:
            for call_info in call_graph[func_name].calls:
                called = call_info.get('name') if isinstance(call_info, dict) else call_info
                if called not in visited:
                    inner_cycles = self._detect_cycles(called, call_graph, visited, rec_stack)
                    cycles.extend(inner_cycles)
                elif called in rec_stack:
                    # Found a cycle
                    cycles.append([func_name, called])
        
        rec_stack.remove(func_name)
        return cycles

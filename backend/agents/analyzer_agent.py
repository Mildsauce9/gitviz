"""
Deterministic Analyzer Agent: 10-Step Architecture Analysis using NetworkX

Replaces LLM-based analyzer with deterministic, graph-based analysis pipeline.
Uses NetworkX for instant, accurate metrics (PageRank, centrality, cycles).
"""

import json
import logging
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, asdict, field
from pathlib import Path
from collections import defaultdict, deque
import time

try:
    import networkx as nx
except ImportError:
    raise ImportError("NetworkX is required. Install with: pip install networkx")

logger = logging.getLogger(__name__)


@dataclass
class ComponentMetrics:
    """Metrics for a component (file/module)"""
    id: str
    name: str
    type: str  # "module", "service", "utility", "test", etc.
    importance_score: float = 0.0  # Global importance across repository
    local_importance_score: float = 0.0  # Importance within its file
    relative_importance: str = "medium"  # "low", "medium", "high" based on context
    centrality_score: float = 0.0
    complexity_score: float = 0.0
    file_count: int = 0
    function_count: int = 0
    class_count: int = 0
    dependency_count: int = 0
    depended_by_count: int = 0
    in_cycle: bool = False
    cycle_ids: List[str] = field(default_factory=list)


@dataclass
class GroupedArchitectureAnalysis:
    """New architecture analysis output with components grouped by file."""
    repository_name: str
    primary_classification: str
    files: List[Dict[str, Any]] = field(default_factory=list)
    links: List[Dict[str, Any]] = field(default_factory=list)
    circular_dependencies: List[List[str]] = field(default_factory=list)
    entry_points: List[Dict[str, Any]] = field(default_factory=list)
    execution_flows: List[Dict[str, Any]] = field(default_factory=list)
    external_integrations: List[str] = field(default_factory=list)
    architecture_patterns: List[Dict[str, Any]] = field(default_factory=list)
    metrics_summary: Dict[str, Any] = field(default_factory=dict)


class DeterministicAnalyzerAgent:
    """
    Deterministic architecture analyzer using NetworkX.
    
    10-Step Process:
    1. Preprocess & filter (remove tests, vendor, generated code)
    2. Classify repository (framework detection)
    3. Detect components (multi-strategy: directory structure, naming conventions)
    4. Analyze dependencies (build graph)
    5. Calculate importance scores (PageRank + betweenness centrality)
    6. Detect architecture patterns (rule-based)
    7. Detect entry points (main functions, routes)
    8. Infer data flows (request/response, batch, event patterns)
    9. Extract external integrations (parse imports)
    10. Validate & format output (cycle detection)
    """
    
    def __init__(self, output_dir: Optional[str] = None):
        """Initialize analyzer"""
        self.output_dir = Path(output_dir or "./output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.graph = nx.DiGraph()
        self.components = {}
        
    async def analyze(
        self,
        parsed_metadata: Dict[str, Any],
        repo_name: str,
        repo_owner: str = "unknown",
        stream_callback: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Main entry point: Execute 10-step deterministic analysis
        
        Args:
            parsed_metadata: Output from ParseAst.analyze_repository()
            repo_name: Repository name
            repo_owner: Repository owner
            
        Returns:
            Enriched analysis_results.json data
        """
        start_time = time.time()
        logger.info(f"Starting deterministic analysis for {repo_owner}/{repo_name}")
        
        try:
            # Step 1: Preprocess & filter
            logger.debug("Step 1: Preprocessing and filtering")
            filtered_files = self._preprocess_and_filter(parsed_metadata)
            
            # Step 2: Classify repository
            logger.debug("Step 2: Classifying repository")
            repo_classification = self._classify_repository(filtered_files)
            
            # Step 3: Detect components
            logger.debug("Step 3: Detecting components")
            components = self._detect_components(filtered_files, repo_classification)
            
            # Step 4: Analyze dependencies
            logger.debug("Step 4: Analyzing dependencies")
            self._analyze_dependencies(filtered_files, components)
            
            # Step 5: Calculate importance scores
            logger.debug("Step 5: Calculating importance scores (PageRank & Centrality)")
            self._calculate_importance_scores()
            
            # Step 6: Detect architecture patterns
            logger.debug("Step 6: Detecting architecture patterns")
            patterns = self._detect_architecture_patterns()
            
            # Step 7: Detect entry points
            logger.debug("Step 7: Detecting entry points")
            entry_points = self._detect_entry_points(filtered_files)
            
            # Step 8: Infer data flows
            logger.debug("Step 8: Inferring data flows")
            execution_flows = self._infer_data_flows(filtered_files, entry_points)
            
            # Step 9: Extract external integrations
            logger.debug("Step 9: Extracting external integrations")
            external_integrations = self._extract_external_integrations(filtered_files)
            
            # Step 10: Validate & format output
            logger.debug("Step 10: Validating and formatting output")
            cycles = self._detect_circular_dependencies()
            
            # NEW: Group components by file for the new output structure
            grouped_files, links = self._group_components_by_file()

            # Build output using the new GroupedArchitectureAnalysis structure
            analysis = GroupedArchitectureAnalysis(
                repository_name=repo_name,
                primary_classification=repo_classification,
                files=grouped_files,
                links=links,
                circular_dependencies=cycles,
                entry_points=entry_points,
                execution_flows=execution_flows,
                external_integrations=external_integrations,
                architecture_patterns=patterns,
                metrics_summary=self._calculate_metrics_summary(),
            )
            
            elapsed = time.time() - start_time
            logger.info(f"Analysis completed in {elapsed:.2f}s")
            
            return {
                "metadata": {
                    "repository": repo_name,
                    "owner": repo_owner,
                    "analysis_timestamp": str(Path(self.output_dir).name),
                    "execution_time_seconds": elapsed,
                },
                "analysis": asdict(analysis),
            }
            
        except Exception as e:
            logger.error(f"Error during analysis: {e}", exc_info=True)
            raise

    def _group_components_by_file(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Groups all components by their parent file and extracts graph links."""
        files_map = defaultdict(lambda: {"name": "", "nodes": [], "file_metrics": {}})
        
        # First, create entries for all file components to capture their metrics
        for comp_id, component in self.components.items():
            if component.type != "module" and not comp_id.startswith("file_"):
                continue
            
            file_path = component.name.replace("📄 ", "")
            files_map[file_path]["name"] = file_path
            files_map[file_path]["file_metrics"] = asdict(component)

        # Now, group all other components (nodes) into their respective files
        for comp_id, component in self.components.items():
            if component.type == "module" or comp_id.startswith("file_"):
                continue # Skip file components themselves

            file_path = self._get_file_path_from_component_id(comp_id)
            if file_path and file_path in files_map:
                files_map[file_path]["nodes"].append(asdict(component))

        # Extract links (edges) from the graph
        links = [
            {
                "from": source,
                "to": target,
                "weight": self.graph[source][target].get("weight", 1),
            }
            for source, target in self.graph.edges()
        ]
        
        return list(files_map.values()), links

    def _get_file_path_from_component_id(self, comp_id: str) -> str:
        """Extracts the file path from a component's ID."""
        # ID format: type_filepath_name, where filepath is underscore-separated
        parts = comp_id.split('__')
        if len(parts) > 1:
            # e.g., func_demo_py__demo_analysis -> demo_py
            file_id_part = parts[0].split('_', 1)[1] if '_' in parts[0] else parts[0]
            # demo_py -> demo.py
            return file_id_part.replace('_', '.')
        return ""

    
    def _preprocess_and_filter(self, parsed_metadata: Dict) -> List[Dict]:
        """
        Step 1: Remove tests, vendor, generated code
        
        Returns:
            Filtered list of files
        """
        files = parsed_metadata.get("files", [])
        
        # Filtering rules
        exclude_patterns = [
            "test_", "_test.py", ".test.js", ".spec.js", ".spec.ts",
            "node_modules/", "venv/", ".venv/", "__pycache__/",
            "dist/", "build/", ".git/", "vendor/", "migrations/",
            "generated/", "protobuf/", ".next/",
        ]
        
        filtered = [
            f for f in files
            if not any(pattern in f.get("path", "") for pattern in exclude_patterns)
        ]
        
        logger.debug(f"Filtered from {len(files)} to {len(filtered)} files")
        return filtered
    
    def _classify_repository(self, files: List[Dict]) -> str:
        """
        Step 2: Classify repository by framework & structure
        
        Returns:
            Classification: "monolithic", "modular", "microservices", "layered"
        """
        classifications = {
            "monolithic": 0,
            "modular": 0,
            "microservices": 0,
            "layered": 0,
        }
        
        # Check for framework indicators
        file_names = [f.get("path", "") for f in files]
        
        # Microservices indicators
        if any("Dockerfile" in p or "docker-compose" in p for p in file_names):
            classifications["microservices"] += 10
        if any("kubernetes" in p or "k8s" in p for p in file_names):
            classifications["microservices"] += 10
        
        # Layered indicators
        if any("controllers" in p or "views" in p or "models" in p for p in file_names):
            classifications["layered"] += 5
        
        # Modular indicators
        if any("modules" in p or "components" in p for p in file_names):
            classifications["modular"] += 10
        
        # Count directory depth (monolithic = shallow, modular = deeper)
        avg_depth = sum(p.count("/") for p in file_names) / len(file_names) if file_names else 1
        
        if avg_depth < 2:
            classifications["monolithic"] += 10
        else:
            classifications["modular"] += avg_depth * 2
        
        # Return classification with highest score
        best_classification = max(classifications, key=classifications.get)
        logger.debug(f"Repository classified as: {best_classification}")
        
        return best_classification
    
    def _detect_components(
        self,
        files: List[Dict],
        classification: str
    ) -> Dict[str, ComponentMetrics]:
        """
        Step 3: Create components for files, functions, and classes
        
        This goes DEEP into the repository structure:
        - Each file is a component
        - Each function within a file is a component
        - Each class within a file is a component
        - Each method within a class is a component
        
        Returns:
            Dictionary of ComponentMetrics by component ID
        """
        components: Dict[str, ComponentMetrics] = {}
        
        for file_data in files:
            path = file_data.get("path", "")
            if not path:
                continue
            
            # Use file path as base for IDs
            file_id_base = path.replace("/", "__").replace(".", "_")
            
            # Strategy 1: Create a component for the FILE itself
            file_comp_id = f"file_{file_id_base}"
            file_type = self._determine_file_type(path)
            
            components[file_comp_id] = ComponentMetrics(
                id=file_comp_id,
                name=f"📄 {path}",
                type=file_type,
                file_count=1,
                function_count=len(file_data.get("functions", [])),
                class_count=len(file_data.get("classes", [])),
            )
            
            # Strategy 2: Create components for each FUNCTION in the file
            functions = file_data.get("functions", [])
            for func in functions:
                func_name = func.get("name", "unknown")
                func_id = f"func_{file_id_base}__{func_name}"
                
                # Get function metadata
                params = func.get("params", [])
                returns = func.get("returns")
                decorators = func.get("decorators", [])
                line_start = func.get("line_start", 0)
                line_end = func.get("line_end", 0)
                
                components[func_id] = ComponentMetrics(
                    id=func_id,
                    name=f"🔧 {func_name}()",
                    type="function",
                    file_count=0,
                    function_count=1,
                    class_count=0,
                )
            
            # Strategy 3: Create components for each CLASS in the file
            classes = file_data.get("classes", [])
            for cls in classes:
                cls_name = cls.get("name", "unknown")
                cls_id = f"class_{file_id_base}__{cls_name}"
                
                # Get class metadata
                methods = cls.get("methods", [])
                attributes = cls.get("attributes", [])
                inherits = cls.get("inherits", [])
                
                components[cls_id] = ComponentMetrics(
                    id=cls_id,
                    name=f"🏛️ {cls_name}",
                    type="class",
                    file_count=0,
                    function_count=len(methods),
                    class_count=1,
                )
                
                # Strategy 4: Create components for each METHOD in the class
                for method in methods:
                    method_name = method.get("name", "unknown")
                    method_id = f"method_{file_id_base}__{cls_name}__{method_name}"
                    
                    components[method_id] = ComponentMetrics(
                        id=method_id,
                        name=f"⚙️ {cls_name}.{method_name}()",
                        type="method",
                        file_count=0,
                        function_count=1,
                        class_count=0,
                    )
        
        self.components = components
        logger.debug(f"Detected {len(components)} detailed components (files + functions + classes + methods)")
        
        return components
    
    def _determine_file_type(self, path: str) -> str:
        """Determine the type/category of a file based on its path"""
        path_lower = path.lower()
        
        # Check by directory or filename patterns
        if "route" in path_lower or "api" in path_lower or "endpoint" in path_lower:
            return "api"
        elif "service" in path_lower:
            return "service"
        elif "model" in path_lower or "schema" in path_lower or "entit" in path_lower:
            return "model"
        elif "util" in path_lower or "helper" in path_lower or "lib" in path_lower:
            return "utility"
        elif "config" in path_lower or "setting" in path_lower:
            return "config"
        elif "middleware" in path_lower or "decorator" in path_lower:
            return "middleware"
        elif "controller" in path_lower:
            return "controller"
        elif "view" in path_lower:
            return "view"
        elif "test" in path_lower or "spec" in path_lower:
            return "test"
        elif "main" in path_lower or "app" in path_lower or "index" in path_lower:
            return "entrypoint"
        else:
            return "module"
    
    def _analyze_dependencies(self, files: List[Dict], components: Dict) -> None:
        """
        Step 4: Build dependency graph at function/method level
        
        This creates edges between:
        - Files that import each other
        - Functions that call other functions
        - Methods that call other methods
        - Classes that inherit from other classes
        """
        # Add nodes for all components
        for comp_id in components:
            self.graph.add_node(comp_id)
        
        # Build helper mappings
        file_to_comp = {}  # file path -> file component ID
        func_name_to_comp = {}  # function name -> function component ID
        class_name_to_comp = {}  # class name -> class component ID
        method_name_to_comp = {}  # "ClassName.method_name" -> method component ID
        
        for comp_id, comp in components.items():
            comp_name = comp.name
            if comp.type in ["api", "service", "model", "utility", "config", "middleware", "controller", "view", "entrypoint", "module"]:
                # File component
                file_path = comp_name.replace("📄 ", "")
                file_to_comp[file_path] = comp_id
            elif comp.type == "function":
                # Function component - extract function name
                func_name = comp_name.replace("🔧 ", "").replace("()", "")
                func_name_to_comp[func_name] = comp_id
            elif comp.type == "class":
                # Class component
                class_name = comp_name.replace("🏛️ ", "")
                class_name_to_comp[class_name] = comp_id
            elif comp.type == "method":
                # Method component - format is "ClassName.method_name()"
                method_full = comp_name.replace("⚙️ ", "").replace("()", "")
                method_name_to_comp[method_full] = comp_id
        
        # Process each file
        for file_data in files:
            file_path = file_data.get("path", "")
            file_id_base = file_path.replace("/", "__").replace(".", "_")
            file_comp_id = f"file_{file_id_base}"
            
            if file_comp_id not in components:
                continue
            
            # EDGE TYPE 1: File-level dependencies (imports)
            dependencies = file_data.get("dependencies", [])
            if isinstance(dependencies, list):
                imports = [dep.get("name") or dep.get("source", "") for dep in dependencies if isinstance(dep, dict)]
            elif isinstance(dependencies, dict):
                imports = dependencies.get("imports", [])
            else:
                imports = []
            
            for imp in imports:
                if not imp:
                    continue
                # Try to find the target file
                target_file_comp = self._find_file_by_import(imp, file_to_comp)
                if target_file_comp and target_file_comp != file_comp_id:
                    self._add_edge(file_comp_id, target_file_comp)
            
            # EDGE TYPE 2: Function call dependencies
            functions = file_data.get("functions", [])
            for func in functions:
                func_name = func.get("name", "")
                func_id = f"func_{file_id_base}__{func_name}"
                
                if func_id not in components:
                    continue
                
                # Connect function to its file
                self._add_edge(file_comp_id, func_id, weight=0.5)
                
                # Connect function to functions it calls
                calls = func.get("calls", [])
                for call in calls:
                    if isinstance(call, dict):
                        called_name = call.get("name", "")
                    else:
                        called_name = str(call)
                    
                    if called_name:
                        # Try to find the called function
                        target_func_id = self._find_function_component(called_name, func_name_to_comp, method_name_to_comp, file_id_base)
                        if target_func_id and target_func_id != func_id:
                            self._add_edge(func_id, target_func_id)
            
            # EDGE TYPE 3: Class and method dependencies
            classes = file_data.get("classes", [])
            for cls in classes:
                cls_name = cls.get("name", "")
                cls_id = f"class_{file_id_base}__{cls_name}"
                
                if cls_id not in components:
                    continue
                
                # Connect class to its file
                self._add_edge(file_comp_id, cls_id, weight=0.5)
                
                # Connect class to parent classes (inheritance)
                inherits = cls.get("inherits", []) or cls.get("base_classes", [])
                for parent_class in inherits:
                    parent_comp_id = class_name_to_comp.get(parent_class)
                    if parent_comp_id and parent_comp_id != cls_id:
                        self._add_edge(cls_id, parent_comp_id, weight=2)
                
                # Process methods in the class
                methods = cls.get("methods", [])
                for method in methods:
                    method_name = method.get("name", "")
                    method_id = f"method_{file_id_base}__{cls_name}__{method_name}"
                    
                    if method_id not in components:
                        continue
                    
                    # Connect method to its class
                    self._add_edge(cls_id, method_id, weight=0.5)
                    
                    # Connect method to functions/methods it calls
                    method_calls = method.get("calls", [])
                    for call in method_calls:
                        if isinstance(call, dict):
                            called_name = call.get("name", "")
                        else:
                            called_name = str(call)
                        
                        if called_name:
                            target_id = self._find_function_component(called_name, func_name_to_comp, method_name_to_comp, file_id_base)
                            if target_id and target_id != method_id:
                                self._add_edge(method_id, target_id)
        
        logger.debug(f"Graph built with {self.graph.number_of_nodes()} nodes and {self.graph.number_of_edges()} edges")
    
    def _add_edge(self, from_id: str, to_id: str, weight: float = 1.0) -> None:
        """Helper to add or update an edge in the graph"""
        if self.graph.has_edge(from_id, to_id):
            self.graph[from_id][to_id]["weight"] += weight
        else:
            self.graph.add_edge(from_id, to_id, weight=weight)
        
        # Update dependency counts
        if from_id in self.components:
            self.components[from_id].dependency_count += 1
        if to_id in self.components:
            self.components[to_id].depended_by_count += 1
    
    def _find_file_by_import(self, import_name: str, file_to_comp: Dict[str, str]) -> Optional[str]:
        """Find which file component an import refers to"""
        if not import_name:
            return None
        
        # Try direct path matching
        potential_paths = [
            import_name.replace(".", "/") + ".py",
            import_name + ".py",
        ]
        
        for path in potential_paths:
            if path in file_to_comp:
                return file_to_comp[path]
        
        # Try partial matching
        import_lower = import_name.lower()
        for file_path, comp_id in file_to_comp.items():
            if import_lower in file_path.lower():
                return comp_id
        
        return None
    
    def _find_function_component(
        self, 
        called_name: str, 
        func_map: Dict[str, str],
        method_map: Dict[str, str],
        current_file_id_base: str
    ) -> Optional[str]:
        """Find which function/method component is being called"""
        if not called_name:
            return None
        
        # Check if it's a direct function call
        if called_name in func_map:
            return func_map[called_name]
        
        # Check if it's a method call (format: "ClassName.method_name")
        if "." in called_name:
            # Could be a method call
            if called_name in method_map:
                return method_map[called_name]
            
            # Try without parentheses
            clean_name = called_name.replace("()", "")
            if clean_name in method_map:
                return method_map[clean_name]
        
        # Try to construct method ID from current file context
        # This handles cases where we know the method name but need to find it in current file
        for method_full, method_id in method_map.items():
            if called_name in method_full and current_file_id_base in method_id:
                return method_id
        
        return None
    
    def _calculate_importance_scores(self) -> None:
        """
        Step 5: Calculate multi-level importance scores
        - Global importance: Across entire repository
        - Local importance: Within each file's components
        - Relative importance: Context-aware classification
        """
        if self.graph.number_of_nodes() == 0:
            logger.warning("Empty graph, skipping score calculation")
            return
        
        # STEP 1: Global importance (entire repository graph)
        pagerank = nx.pagerank(self.graph, weight="weight")
        betweenness = nx.betweenness_centrality(self.graph, weight="weight")
        
        max_pagerank = max(pagerank.values()) if pagerank else 1.0
        max_betweenness = max(betweenness.values()) if betweenness else 1.0
        
        # STEP 2: Local importance (per-file subgraphs)
        file_subgraphs = self._create_file_subgraphs()
        local_scores = {}
        
        for file_id, subgraph in file_subgraphs.items():
            if subgraph.number_of_nodes() == 0:
                continue
            
            try:
                # PageRank within this file's components only
                local_pagerank = nx.pagerank(subgraph, weight="weight")
                max_local = max(local_pagerank.values()) if local_pagerank else 1.0
                
                for comp_id, score in local_pagerank.items():
                    local_scores[comp_id] = score / max_local if max_local > 0 else 0
            except Exception as e:
                logger.debug(f"Could not calculate local PageRank for {file_id}: {e}")
                # Fall back to degree centrality for this file
                for node in subgraph.nodes():
                    local_scores[node] = subgraph.degree(node) / max(1, subgraph.number_of_nodes())
        
        # STEP 3: Calculate dependency impact score
        max_depended = max(
            (c.depended_by_count for c in self.components.values()),
            default=1
        )
        
        # STEP 4: Update component metrics with multi-level scores
        for comp_id, component in self.components.items():
            # Global importance (how important across entire repo)
            component.importance_score = pagerank.get(comp_id, 0) / max_pagerank if max_pagerank > 0 else 0
            component.centrality_score = betweenness.get(comp_id, 0) / max_betweenness if max_betweenness > 0 else 0
            
            # Local importance (how important within its file)
            component.local_importance_score = local_scores.get(comp_id, 0)
            
            # Classify relative importance based on context
            component.relative_importance = self._classify_relative_importance(
                component.importance_score,
                component.local_importance_score,
                component.type,
                component.depended_by_count / max_depended if max_depended > 0 else 0
            )
            
            # Enhanced complexity score using multiple factors
            component.complexity_score = (
                component.importance_score * 0.4 +  # Global graph importance
                component.centrality_score * 0.3 +  # Bridge node importance
                (component.depended_by_count / max_depended) * 0.2 +  # Usage frequency
                ((component.function_count + component.class_count) / 100) * 0.1  # Size/complexity
            )
        
        logger.debug(f"Multi-level importance scores calculated for {len(self.components)} components")
    
    def _create_file_subgraphs(self) -> Dict[str, nx.DiGraph]:
        """Create subgraphs for each file's internal components"""
        file_graphs = {}
        
        for comp_id, component in self.components.items():
            # Extract file ID from component ID
            file_id = self._get_file_id_from_component(comp_id, component.type)
            
            if not file_id:
                continue
            
            # Initialize subgraph for this file
            if file_id not in file_graphs:
                file_graphs[file_id] = nx.DiGraph()
            
            # Add node to file's subgraph
            file_graphs[file_id].add_node(comp_id)
        
        # Add edges that stay within the same file
        for source, target in self.graph.edges():
            source_file = self._get_file_id_from_component(
                source, 
                self.components.get(source, ComponentMetrics(id=source, name=source, type="unknown")).type
            )
            target_file = self._get_file_id_from_component(
                target,
                self.components.get(target, ComponentMetrics(id=target, name=target, type="unknown")).type
            )
            
            if source_file == target_file and source_file in file_graphs:
                file_graphs[source_file].add_edge(
                    source, target,
                    **self.graph[source][target]
                )
        
        logger.debug(f"Created {len(file_graphs)} file subgraphs")
        return file_graphs
    
    def _get_file_id_from_component(self, comp_id: str, comp_type: str) -> str:
        """Extract file ID from component ID"""
        if comp_type == "module" or comp_id.startswith("file_"):
            return comp_id
        
        # For functions/classes/methods, extract file path from ID
        # Format: func_<file_path>_<function_name>
        # Format: class_<file_path>_<class_name>
        # Format: method_<file_path>_<class_name>_<method_name>
        parts = comp_id.split("_", 1)
        if len(parts) >= 2:
            prefix = parts[0]  # "func", "class", "method"
            rest = parts[1]
            
            # Find the last occurrence of function/class/method name separator
            if prefix == "method":
                # method_file_path_ClassName_method_name
                # We need to find where ClassName starts
                file_parts = rest.split("_")
                # Heuristic: CamelCase indicates class name start
                for i, part in enumerate(file_parts):
                    if part and part[0].isupper():
                        # Found class name, everything before is file path
                        file_path = "_".join(file_parts[:i])
                        return f"file_{file_path}"
            else:
                # func_file_path_function_name or class_file_path_ClassName
                # Similar heuristic
                file_parts = rest.split("_")
                for i, part in enumerate(file_parts):
                    # If it looks like a function/class name (starts with uppercase for class, or is last part)
                    if i == len(file_parts) - 1:
                        # Last part is the name
                        file_path = "_".join(file_parts[:i]) if i > 0 else rest
                        return f"file_{file_path}"
                    elif part and part[0].isupper():
                        # Found class name
                        file_path = "_".join(file_parts[:i])
                        return f"file_{file_path}"
        
        return ""
    
    def _classify_relative_importance(
        self,
        global_score: float,
        local_score: float,
        comp_type: str,
        depended_by_ratio: float
    ) -> str:
        """
        Classify component importance based on context
        
        Rules:
        - High: Important both locally AND globally (critical)
        - Medium: Important globally OR important locally (significant)
        - Low: Not important in either context (utility/helper)
        
        Args:
            global_score: PageRank score across entire repository (0-1)
            local_score: PageRank score within file (0-1)
            comp_type: Component type (module, function, class, method)
            depended_by_ratio: Ratio of components that depend on this (0-1)
        
        Returns:
            "high", "medium", or "low"
        """
        if comp_type == "module":
            # Files judged primarily by global importance and usage
            if global_score > 0.6 or depended_by_ratio > 0.5:
                return "high"  # Critical file used by many
            elif global_score > 0.3 or depended_by_ratio > 0.2:
                return "medium"  # Moderately important file
            else:
                return "low"  # Utility file
        
        # Functions/classes/methods judged by both local and global context
        if global_score > 0.5 and local_score > 0.5:
            return "high"  # Critical: important everywhere
        elif global_score > 0.5 or local_score > 0.7:
            return "high"  # Important in at least one major way
        elif global_score > 0.3 or local_score > 0.5 or depended_by_ratio > 0.3:
            return "medium"  # Significant: important somewhere
        else:
            return "low"  # Utility: helper function
    
    def _detect_architecture_patterns(self) -> List[Dict[str, Any]]:
        """
        Step 6: Detect architectural patterns using rules
        
        Returns:
            List of detected patterns with confidence scores
        """
        patterns = []
        
        # Pattern 1: Hub-and-Spoke (one central component)
        in_degrees = dict(self.graph.in_degree())
        out_degrees = dict(self.graph.out_degree())
        
        max_in = max(in_degrees.values()) if in_degrees else 0
        max_out = max(out_degrees.values()) if out_degrees else 0
        
        if max_in > len(self.components) * 0.5:  # One component depended on by 50%+ others
            central_comp = [c for c, d in in_degrees.items() if d == max_in][0]
            patterns.append({
                "name": "Hub-and-Spoke",
                "confidence": 0.8,
                "description": f"{central_comp} is a central hub depended on by {max_in} components",
            })
        
        # Pattern 2: Layered Architecture
        # Try to detect if components can be organized in layers
        layers = self._detect_layers()
        if len(layers) >= 3:
            patterns.append({
                "name": "Layered Architecture",
                "confidence": 0.7,
                "description": f"Detected {len(layers)} distinct layers",
                "layers": layers,
            })
        
        # Pattern 3: Microservices Pattern (many independent nodes)
        independent_nodes = [n for n in self.graph.nodes() if self.graph.in_degree(n) == 0 and self.graph.out_degree(n) == 0]
        if len(independent_nodes) > len(self.graph.nodes()) * 0.3:
            patterns.append({
                "name": "Microservices Pattern",
                "confidence": 0.6,
                "description": f"{len(independent_nodes)} independent components detected",
            })
        
        logger.debug(f"Detected {len(patterns)} architecture patterns")
        return patterns
    
    def _detect_layers(self) -> List[List[str]]:
        """Detect if graph can be organized in layers (topological levels)"""
        try:
            # Get topological levels
            layers = []
            visited = set()
            
            # Find roots (no incoming edges)
            roots = [n for n in self.graph.nodes() if self.graph.in_degree(n) == 0]
            
            if not roots:
                return layers
            
            current_layer = roots
            while current_layer:
                layers.append(current_layer)
                visited.update(current_layer)
                
                # Find next layer (depends only on current layer)
                next_layer = []
                for node in self.graph.nodes():
                    if node not in visited:
                        predecessors = set(self.graph.predecessors(node))
                        if predecessors and predecessors.issubset(visited):
                            next_layer.append(node)
                
                current_layer = next_layer
            
            return layers
        except Exception as e:
            logger.debug(f"Error detecting layers: {e}")
            return []
    
    def _detect_entry_points(self, files: List[Dict]) -> List[Dict[str, Any]]:
        """
        Step 7: Detect entry points (main functions, routes, CLI commands)
        
        Returns:
            List of entry point information
        """
        entry_points = []
        
        entry_point_names = [
            "main", "app", "cli", "run", "start",
            "index", "server", "wsgi", "asgi"
        ]
        
        for file_data in files:
            path = file_data.get("path", "")
            functions = file_data.get("functions", [])
            
            for func in functions:
                func_name = func.get("name", "")
                
                if func_name in entry_point_names or func_name.startswith("main"):
                    entry_points.append({
                        "name": func_name,
                        "file": path,
                        "type": "function",
                        "line": func.get("line_start", 0),
                    })
                
                # Check for decorators indicating entry points
                decorators = func.get("decorators", [])
                if any("route" in d.lower() or "api" in d.lower() for d in decorators):
                    entry_points.append({
                        "name": func_name,
                        "file": path,
                        "type": "route",
                        "line": func.get("line_start", 0),
                    })
        
        logger.debug(f"Detected {len(entry_points)} entry points")
        return entry_points
    
    def _infer_data_flows(
        self,
        files: List[Dict],
        entry_points: List[Dict]
    ) -> List[Dict[str, Any]]:
        """
        Step 8: Infer data flow patterns (request/response, batch, event)
        
        Returns:
            List of execution flows from entry points
        """
        flows = []
        
        for ep in entry_points:
            # Try to trace execution path from this entry point
            flow = {
                "entry_point": ep["name"],
                "file": ep["file"],
                "pattern_type": self._detect_flow_pattern(ep, files),
                "description": "",
            }
            
            # Infer pattern based on file location and function name
            if "test" in ep["file"].lower():
                flow["pattern_type"] = "test"
            elif any(word in ep["name"].lower() for word in ["post", "put", "delete", "get"]):
                flow["pattern_type"] = "http_request"
            elif any(word in ep["name"].lower() for word in ["process", "batch", "job"]):
                flow["pattern_type"] = "batch_process"
            elif any(word in ep["name"].lower() for word in ["listen", "subscribe", "event"]):
                flow["pattern_type"] = "event_driven"
            
            flows.append(flow)
        
        logger.debug(f"Inferred {len(flows)} data flows")
        return flows
    
    def _detect_flow_pattern(self, entry_point: Dict, files: List[Dict]) -> str:
        """Detect data flow pattern for an entry point"""
        ep_file = entry_point.get("file", "")
        
        if "api" in ep_file or "route" in ep_file:
            return "http_request"
        elif "worker" in ep_file or "job" in ep_file:
            return "batch_process"
        elif "listen" in ep_file or "event" in ep_file:
            return "event_driven"
        else:
            return "synchronous"
    
    def _extract_external_integrations(self, files: List[Dict]) -> List[str]:
        """
        Step 9: Extract external service integrations from imports
        
        Returns:
            List of external integration names
        """
        external_packages = set()
        
        internal_modules = {c.name.lower() for c in self.components.values()}
        
        for file_data in files:
            # Handle both old format (dict with "imports" key) and new format (list of dependency objects)
            dependencies = file_data.get("dependencies", [])
            
            if isinstance(dependencies, dict):
                # Old format: {"imports": ["module1", "module2"]}
                imports = dependencies.get("imports", [])
            elif isinstance(dependencies, list):
                # New format: [{"name": "module.Class", "source": "module", ...}, ...]
                imports = []
                for dep in dependencies:
                    if isinstance(dep, dict):
                        # Prefer "source" for the top-level package, fallback to "name"
                        source = dep.get("source", "")
                        name = dep.get("name", "")
                        imports.append(source if source else name)
            else:
                imports = []
            
            for imp in imports:
                if not imp:
                    continue
                    
                # Check if it's an external package (not internal)
                imp_lower = imp.lower()
                if not any(internal in imp_lower for internal in internal_modules):
                    # Get top-level package name
                    top_package = imp.split(".")[0].split("/")[0]
                    
                    # Filter out standard library
                    if top_package not in ["os", "sys", "json", "time", "logging", "asyncio", "typing", "pathlib", "re", "datetime", "collections"]:
                        external_packages.add(top_package)
        
        external_list = sorted(list(external_packages))
        logger.debug(f"Found {len(external_list)} external integrations")
        
        return external_list
    
    def _detect_circular_dependencies(self) -> List[List[str]]:
        """
        Step 10: Detect circular dependencies using NetworkX
        
        Returns:
            List of cycles (lists of component IDs)
        """
        cycles = list(nx.simple_cycles(self.graph))
        
        # Mark components in cycles
        cycle_set = set()
        for cycle in cycles:
            cycle_set.update(cycle)
            for comp_id in cycle:
                if comp_id in self.components:
                    self.components[comp_id].in_cycle = True
                    self.components[comp_id].cycle_ids = [c for c in cycle if c != comp_id]
        
        logger.debug(f"Detected {len(cycles)} circular dependencies")
        return cycles
    
    # Helper methods
    
    def _build_graph_dict(self) -> Dict[str, Any]:
        """Deprecated: This method is replaced by _group_components_by_file."""
        logger.warning("Deprecated: _build_graph_dict is no longer the primary output format.")
        return {}
    
    def _calculate_metrics_summary(self) -> Dict[str, Any]:
        """Calculate summary metrics for the architecture"""
        return {
            "total_components": len(self.components),
            "total_dependencies": self.graph.number_of_edges(),
            "avg_importance_score": (
                sum(c.importance_score for c in self.components.values()) / len(self.components)
                if self.components else 0
            ),
            "max_importance_score": (
                max((c.importance_score for c in self.components.values()), default=0)
            ),
            "avg_complexity": (
                sum(c.complexity_score for c in self.components.values()) / len(self.components)
                if self.components else 0
            ),
            "components_in_cycles": sum(1 for c in self.components.values() if c.in_cycle),
            "graph_density": nx.density(self.graph),
            "is_dag": nx.is_directed_acyclic_graph(self.graph),
        }

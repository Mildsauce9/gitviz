"""Mermaid Agent: Deterministic (no LLM) generation of Mermaid flowchart diagrams

Pure Python string-building task. Converts architecture analysis JSON into 
valid, reliable Mermaid syntax for visualization.
"""

import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class MermaidAgent:
    """
    Deterministic Mermaid diagram generator.
    
    Converts architecture analysis.json into valid Mermaid flowchart syntax.
    No LLM calls - pure string generation.
    
    Output: Valid Mermaid diagram code suitable for rendering.
    """
    
    def __init__(self, output_dir: Optional[str] = None):
        """Initialize Mermaid generator"""
        self.output_dir = output_dir
    
    def generate(
        self,
        final_results: Dict[str, Any],
        repo_name: str,
    ) -> str:
        """
        Generate Mermaid diagram from the new grouped analysis results.
        
        Args:
            final_results: Complete analysis with components grouped by file.
            repo_name: Repository name for diagram title.
            
        Returns:
            Valid Mermaid flowchart code.
        """
        logger.info(f"Generating Mermaid diagram for {repo_name} using new grouped structure.")
        
        try:
            analysis = final_results.get("analysis", {})
            files = analysis.get("files", [])
            links = analysis.get("links", [])
            
            # Start diagram
            lines = [
                "flowchart TD",
                f'    title["{repo_name} Architecture"]',
                "",
            ]
            
            all_node_ids = set()

            # Create a subgraph for each file, containing its nodes (methods, classes)
            for file_data in files:
                file_id = self._sanitize_id(file_data.get("name", "unknown_file"))
                file_name = file_data.get("name", "Unknown File")
                nodes_in_file = file_data.get("nodes", [])
                
                lines.append(f"    %% === File: {file_name} ===")
                lines.append(f'    subgraph {file_id} ["📄 {file_name}"]')
                
                for node in nodes_in_file:
                    node_id = self._sanitize_id(node.get("id", "unknown"))
                    node_name = node.get("name", "Unknown")
                    node_type = node.get("type", "unknown")
                    
                    node_def = self._create_node_with_shape(node_id, node_name, node_type)
                    lines.append(f"        {node_def}")
                    all_node_ids.add(node_id)
                
                lines.append("    end")
                lines.append("")

            # Add edges (links) between the nodes
            lines.append("    %% === DEPENDENCIES & DATA FLOWS ===")
            edge_set = set()
            
            for link in links:
                from_id = self._sanitize_id(link.get("from", ""))
                to_id = self._sanitize_id(link.get("to", ""))
                
                # Only draw links between nodes that were actually rendered
                if from_id not in all_node_ids or to_id not in all_node_ids:
                    continue

                weight = link.get("weight", 1)
                edge_type = link.get("type", "dependency")
                
                # Skip invalid or duplicate edges
                if from_id == to_id or not from_id or not to_id:
                    continue
                edge_key = (from_id, to_id)
                if edge_key in edge_set:
                    continue
                edge_set.add(edge_key)
                
                edge_line = self._create_edge(from_id, to_id, weight, edge_type)
                lines.append(f"    {edge_line}")
            
            lines.append("")
            
            # Apply styling to all rendered nodes
            lines.append("    %% === NODE STYLING ===")
            all_nodes = [node for file in files for node in file.get("nodes", [])]
            for node in all_nodes:
                node_id = self._sanitize_id(node.get("id", "unknown"))
                if node_id not in all_node_ids:
                    continue

                node_type = node.get("type", "module")
                risk_level = node.get("risk_level", "low")
                importance = node.get("importance_score", 0)
                in_cycle = node.get("in_cycle", False)
                
                css_class = self._determine_css_class(node_type, risk_level, importance, in_cycle)
                if self._is_valid_class_name(css_class):
                    lines.append(f"    class {node_id} {css_class}")
            
            lines.append("")
            
            # Add class definitions (CSS styling)
            lines.extend(self._get_class_definitions())
            
            mermaid_code = "\n".join(lines)
            logger.debug(f"Generated Mermaid diagram with {len(lines)} lines")
            
            self._validate_mermaid_syntax(mermaid_code)
            
            return mermaid_code
            
        except Exception as e:
            logger.error(f"Error generating Mermaid diagram: {e}", exc_info=True)
            raise
    
    def _organize_into_layers(self, components: List[Dict]) -> Dict[str, List[Dict]]:
        """Organize components into architectural layers"""
        layers = {
            "Layer 0: External Integrations": [],
            "Layer 1: Entry Points / API": [],
            "Layer 2: Request Handlers / Controllers": [],
            "Layer 3: Session & State Management": [],
            "Layer 4: Core Business Logic": [],
            "Layer 5: Services": [],
            "Layer 6: Data Access / Repositories": [],
            "Layer 7: Utilities & Helpers": [],
        }
        
        for comp in components:
            comp_type = comp.get("type", "module")
            comp_name = comp.get("name", "").lower()
            
            # Layer assignment based on type and name patterns
            if "external" in comp_type or "integration" in comp_name:
                layers["Layer 0: External Integrations"].append(comp)
            elif comp_type in ["entrypoint", "api"] or "main" in comp_name or "index" in comp_name:
                layers["Layer 1: Entry Points / API"].append(comp)
            elif comp_type == "controller" or "handler" in comp_name or "controller" in comp_name:
                layers["Layer 2: Request Handlers / Controllers"].append(comp)
            elif "session" in comp_name or "state" in comp_name or "manager" in comp_name:
                layers["Layer 3: Session & State Management"].append(comp)
            elif comp_type in ["service", "middleware"]:
                layers["Layer 5: Services"].append(comp)
            elif comp_type in ["model", "data"] or "repository" in comp_name or "database" in comp_name:
                layers["Layer 6: Data Access / Repositories"].append(comp)
            elif comp_type in ["utility", "utils"] or "util" in comp_name or "helper" in comp_name:
                layers["Layer 7: Utilities & Helpers"].append(comp)
            else:
                # Default to core business logic
                layers["Layer 4: Core Business Logic"].append(comp)
        
        return layers
    
    def _create_node_with_shape(self, node_id: str, label: str, comp_type: str) -> str:
        """Create node definition with appropriate Mermaid shape"""
        # Clean label - remove emoji prefixes for cleaner display
        clean_label = label.replace("📄 ", "").replace("🔧 ", "").replace("🏛️ ", "").replace("⚙️ ", "")
        
        # Shape selection based on component type
        if comp_type in ["api", "entrypoint"]:
            # Stadium/pill shape for entry points
            return f'{node_id}(["{clean_label}"])'
        elif comp_type in ["controller", "service", "middleware"]:
            # Rounded rectangle for handlers/services
            return f'{node_id}("{clean_label}")'
        elif comp_type in ["model", "data"]:
            # Cylinder for data/repos
            return f'{node_id}[(("{clean_label}"))]'
        elif comp_type == "function":
            # Rounded rectangle for processing functions
            return f'{node_id}("{clean_label}")'
        elif comp_type == "class":
            # Rectangle for classes
            return f'{node_id}["{clean_label}"]'
        elif comp_type == "method":
            # Rounded rectangle for methods
            return f'{node_id}("{clean_label}")'
        else:
            # Default rectangle for utilities and core logic
            return f'{node_id}["{clean_label}"]'
    
    def _create_edge(self, from_id: str, to_id: str, weight: float, edge_type: str) -> str:
        """Create edge with appropriate arrow style and label"""
        # Determine arrow style
        if weight > 0.8:
            arrow = "==>"  # Thick arrow for critical paths
        elif edge_type == "optional":
            arrow = "-..->"  # Dotted for optional
        elif edge_type == "bidirectional":
            arrow = "<-->"  # Bidirectional
        else:
            arrow = "-->"  # Normal dependency
        
        # Add label if weight is significant
        if weight > 1:
            return f'{from_id} {arrow}|"weight: {weight:.1f}"| {to_id}'
        else:
            return f'{from_id} {arrow} {to_id}'
    
    def _determine_css_class(self, comp_type: str, risk_level: str, importance: float, in_cycle: bool) -> str:
        """Determine CSS class for a component (priority: risk > cycle > importance > type)"""
        # Risk level takes highest priority
        if risk_level == "critical":
            return "critical"
        elif risk_level == "high":
            return "high_risk"
        elif risk_level == "medium":
            return "medium_risk"
        
        # Circular dependency
        if in_cycle:
            return "circular"
        
        # High importance
        if importance > 0.7:
            return "high_importance"
        
        # Type-based styling
        type_map = {
            "api": "api",
            "entrypoint": "entry_point",
            "controller": "controller",
            "service": "service",
            "model": "data",
            "data": "data",
            "utility": "utils",
            "utils": "utils",
            "function": "function",
            "class": "classType",  # Renamed to avoid Mermaid reserved keyword
            "method": "method",
        }
        
        return type_map.get(comp_type, "module")
    
    def _sanitize_id(self, identifier: str) -> str:
        """Convert identifier to valid Mermaid ID"""
        # Replace special characters with underscores
        sanitized = "".join(
            c if c.isalnum() else "_" for c in identifier
        )
        # Remove consecutive underscores
        while "__" in sanitized:
            sanitized = sanitized.replace("__", "_")
        # Ensure starts with letter or number
        if sanitized and not sanitized[0].isalnum():
            sanitized = "c_" + sanitized
        return sanitized or "unknown"
    
    def _is_valid_class_name(self, class_name: str) -> bool:
        """Validate that class name contains only alphanumeric and underscore"""
        if not class_name:
            return False
        # Class names should be alphanumeric and underscores only, no spaces or dashes
        return all(c.isalnum() or c == "_" for c in class_name)
    
    def _validate_mermaid_syntax(self, mermaid_code: str) -> None:
        """
        Validate Mermaid syntax for common errors
        
        Args:
            mermaid_code: The generated Mermaid code
            
        Raises:
            ValueError: If syntax errors are detected
        """
        lines = mermaid_code.split("\n")
        
        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()
            
            # Check for multiple classes on same line (invalid syntax)
            if stripped.startswith("class "):
                # Format should be: class nodeId singleClassName
                parts = stripped.split()
                if len(parts) > 3:
                    raise ValueError(
                        f"Line {line_num}: Invalid class definition has multiple classes. "
                        f"Mermaid only supports one class per node. Found: {stripped}"
                    )
                
                # Validate class name (no spaces, valid characters)
                if len(parts) == 3:
                    class_name = parts[2]
                    if not self._is_valid_class_name(class_name):
                        logger.warning(
                            f"Line {line_num}: Invalid class name '{class_name}' contains invalid characters"
                        )
            
            # Check for unbalanced quotes in node definitions
            if "[" in stripped and "]" in stripped:
                quote_count = stripped.count('"')
                if quote_count % 2 != 0:
                    raise ValueError(
                        f"Line {line_num}: Unbalanced quotes in node definition: {stripped}"
                    )
            
            # Check for invalid arrow syntax
            if "-->" in stripped:
                # Valid patterns: "a --> b" or "a -->|label| b"
                if "-->|" in stripped and not stripped.endswith(""):
                    if stripped.count("|") < 2:
                        raise ValueError(
                            f"Line {line_num}: Invalid edge label syntax: {stripped}"
                        )
        
        logger.debug("Mermaid syntax validation passed")
    
    def _get_class_definitions(self) -> List[str]:
        """Generate CSS class definitions for Mermaid"""
        return [
            "    %% === STYLING DEFINITIONS ===",
            "",
            "    %% Component type styling",
            "    classDef api fill:#fff3e0,stroke:#f57c00,stroke-width:2px,color:#e65100,font-weight:bold",
            "    classDef entry_point fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#1b5e20,font-weight:bold",
            "    classDef controller fill:#f8e71c,stroke:#b8a812,stroke-width:2px,color:#000,font-weight:bold",
            "    classDef service fill:#e0f2f1,stroke:#00796b,stroke-width:2px,color:#004d40,font-weight:bold",
            "    classDef data fill:#e8f5e9,stroke:#388e3c,stroke-width:2px,color:#1b5e20,font-weight:bold",
            "    classDef utils fill:#fce4ec,stroke:#c2185b,stroke-width:2px,color:#880e4f",
            "    classDef function fill:#e3f2fd,stroke:#1976d2,stroke-width:2px,color:#0d47a1",
            "    classDef classType fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#4a148c",
            "    classDef method fill:#e1bee7,stroke:#8e24aa,stroke-width:2px,color:#4a148c",
            "    classDef module fill:#b8e986,stroke:#7a9a52,stroke-width:2px,color:#000",
            "",
            "    %% Risk level styling (overrides type styling)",
            "    classDef critical fill:#ffcdd2,stroke:#d32f2f,stroke-width:3px,color:#d32f2f,font-weight:bold",
            "    classDef high_risk fill:#e67e22,stroke:#c5621a,stroke-width:2px,color:#fff,font-weight:bold",
            "    classDef medium_risk fill:#f39c12,stroke:#c4820d,stroke-width:2px,color:#fff",
            "",
            "    %% Importance and special markers",
            "    classDef high_importance fill:#ffeb3b,stroke:#f57f17,stroke-width:3px,color:#f57f17,font-weight:bold",
            "    classDef circular fill:#e91e63,stroke:#ad1457,stroke-width:3px,stroke-dasharray:5 5,color:#fff,font-weight:bold",
            "    classDef bridge fill:#e8d5f2,stroke:#512da8,stroke-width:2px,color:#512da8",
            "",
            "    %% External services",
            "    classDef external fill:#e1f5ff,stroke:#0288d1,stroke-width:3px,color:#01579b,font-weight:bold",
        ]

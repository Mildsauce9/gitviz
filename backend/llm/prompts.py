"""Prompt templates for LLM analysis"""


CODE_ANALYSIS_PROMPT = """Analyze the following {language} code and extract structural information.

File: {file_path}

Code:
```{language}
{code_snippet}
```

Extract and return a JSON with the following structure:
{{
    "functions": [
        {{
            "name": "function_name",
            "params": ["param1", "param2"],
            "returns": "return_type",
            "calls": ["called_function1", "called_function2"],
            "line_start": 10,
            "line_end": 25
        }}
    ],
    "classes": [
        {{
            "name": "ClassName",
            "methods": ["method1", "method2"],
            "inherits": ["BaseClass"],
            "attributes": ["attr1", "attr2"]
        }}
    ],
    "dependencies": {{
        "imports": ["os", "sys"],
        "from_imports": ["module.submodule.function"]
    }},
    "summary": "Brief summary of what this file does"
}}

Focus on:
1. All function/method definitions with their parameters
2. Class definitions and inheritance
3. Function calls and relationships
4. Import statements
5. Key business logic"""


REPOSITORY_SUMMARY_PROMPT = """Summarize the architecture and purpose of this repository based on the analyzed files.

Repository Structure:
{repo_structure}

File Summaries:
{file_summaries}

Call Graph Overview:
{call_graph_summary}

Provide a comprehensive summary including:
1. Main purpose and functionality
2. Architecture and design patterns
3. Key components and their relationships
4. Data flow through the system
5. Potential entry points for visualization"""


EXECUTION_FLOW_PROMPT = """Trace the execution flow from the given entry points.

Entry Points: {entry_points}
Call Graph: {call_graph}
Files: {file_list}

Identify and trace:
1. Primary execution path from each entry point
2. Key decision points and branching
3. Data transformations
4. Important function sequences
5. External dependencies and APIs called

Return as a detailed execution trace that can be visualized as a flowchart."""


ANALYZER_AGENT_PROMPT = """You are an architectural analysis engine. Convert the parsed codebase metadata into a structured architectural analysis.

CRITICAL: Output ONLY valid JSON matching the schema below. No markdown, no explanations outside JSON structure.

INPUT METADATA: 
Repository: {repo_name}
Total Files: {total_files}
Primary Language: {primary_language}
Frameworks Detected: {detected_frameworks}

File Summary:
{file_summary}

Parsed Metadata:
{parsed_metadata}

ANALYSIS ALGORITHM (Execute in order):

STEP 1: PREPROCESSING & FILTERING
- Identify and exclude test files, vendor dependencies, generated code
- Build import dependency graph: nodes=files, edges=imports
- Extract language information from file extensions
- Create normalized file paths

STEP 2: REPOSITORY CLASSIFICATION
Classify repository type by framework/pattern indicators:
- web_backend: flask, django, fastapi, express, spring (need >=3 indicators)
- web_frontend: react, vue, angular, svelte (need >=3 indicators)
- ml_pipeline: tensorflow, pytorch, scikit-learn, keras (need >=3 indicators)
- data_pipeline: airflow, dbt, spark, pandas (need >=3 indicators)
- cli_tool: argparse, click, cobra (need >=2 indicators)
- library: setup.py, package.json alone (need >=2 indicators)
- microservice: fastapi/flask + dockerfile + k8s (need >=3 indicators)
- hybrid_architecture: combination of multiple patterns
- state_management: heavy client-side state handling
- document_processing: file/content manipulation focus

Output: {{ "primary_type": "detected_type", "confidence": "high|medium|low", "indicators": [list] }}

STEP 3: COMPONENT DETECTION - Multi-Strategy Approach
Choose strategy based on repo size and structure:

IF small_repo (<50 files) AND single_file_detected:
  USE semantic_grouping_strategy:
    a) Analyze function call relationships within file
    b) Group functions by semantic purpose (e.g., "document_processing", "api_routes", "utilities")
    c) Calculate cohesion: internal_calls / (internal_calls + external_calls)
    d) Create components with: id, name, type, description, functions[], file_count, technology_stack

IF monorepo OR multiple_directories:
  USE directory_based_strategy:
    a) Split by top-level directories (depth 2)
    b) Each directory = component
    c) Merge directories with <5 files into "utilities"

IF framework_detected:
  USE framework_convention_strategy:
    - flask: routes, models, templates, static, utils -> separate components
    - react: components/, containers/, pages/, utils/ -> separate components
    - django: apps, models, views, urls, templates -> separate components
- state_management: state handlers, stores, reducers
- session_handling: session storage, auth, tokens
- configuration: env vars, settings, feature flags
- middleware: interceptors, validators, guards

Output: components[] with {{ id, name, type, description, functions[], file_count, technology_stack, cohesion_score }}

STEP 4: DEPENDENCY ANALYSIS
Build component dependency graph:
- For each component, count internal dependencies
- For each external dependency: identify which component and why
- Mark circular dependencies as "bidirectional"
- Extract external services: databases, APIs, message queues, caches

STEP 5: IMPORTANCE SCORING
Calculate importance using graph centrality:
  a) PageRank: importance based on incoming edges (who depends on me?)
  b) In-degree: count of components that call this one
  c) Betweenness centrality: how often on shortest path between other components
  d) Special boost: +0.2 for entry points, +0.1 for frameworks

  importance = (0.5 * pagerank) + (0.3 * in_degree_normalized) + (0.2 * betweenness) + entry_point_bonus
  
Rank components by importance score (descending)

STEP 6: ARCHITECTURE PATTERN DETECTION
Test against patterns using rule-based scoring:

layered:
  - Score += 1 if 3+ distinct layers detected
  - Score += 1 if files organized by layer (e.g., api/, business/, data/)
  - Score += 1 if clear dependency direction (top-to-bottom)

mvc:
  - Score += 1 if model/ + view/ + controller/ directories found
  - Score += 1 if framework is django/rails/spring
  - Score += 1 if clear model-view-controller patterns

microkernel:
  - Score += 1 if core/ + plugins/ structure
  - Score += 1 if isolated plugin loading
  - Score += 1 if loose coupling between plugins

event_driven:
  - Score += 2 if event/kafka/rabbitmq detected
  - Score += 1 if listener/handler patterns
  - Score += 1 if pub/sub or emit/on patterns

pipeline:
  - Score += 1 if linear execution path detected in call graph
  - Score += 1 if input -> transform -> output pattern
  - Score += 1 if batch/streaming processing

Select pattern with highest score. If tie, choose based on framework hints.

STEP 7: ENTRY POINT DETECTION
Identify system entry points:
- For web: detect @route/@app.route decorators, map to execution flows
- For CLI: detect argparse/click/main() functions
- For libraries: detect __init__.py exports
- For pipelines: detect DAG entry nodes

For each entry point, trace execution flow from parsed execution_flows data.

STEP 8: DATA FLOW ANALYSIS
Infer data flow pattern:
- request_response: API endpoints receive request, return response (web apps)
- batch_processing: read input files, transform, write output (data pipelines)
- event_driven: events trigger handlers, produce new events (event systems)
- stream_processing: continuous input stream, transform, output stream (streaming)
- MUST define clear top-down flow direction
- MUST identify layer violations
- MUST validate against circular dependencies
- MUST specify allowed cross-layer communication patterns

Map data flow: input -> component1 -> component2 -> ... -> output
Label edges with data types if available (files, json, database_records, messages)

STEP 9: EXTERNAL INTEGRATIONS
Extract external services from imports and architecture:
- Databases: postgresql, mongodb, redis, dynamodb
- APIs: openai, anthropic, huggingface, stripe
- Message Queues: rabbitmq, kafka, sqs
- Infrastructure: docker, kubernetes, aws, gcp

STEP 10: VALIDATION & OUTPUT
Validate output:
- All component_ids are valid snake_case
- All files in component_file_mapping exist
- All edges reference existing components
- No component has >40 files
- Output size <200 KB

OUTPUT SCHEMA (REQUIRED - Output this exact JSON structure):
{{
  "analysis_metadata": {{
    "confidence": "high|medium|low",
    "warnings": []
  }},
  "repository": {{
    "name": "{repo_name}",
    "type": "primary_type",
    "type_confidence": 0.85,
    "primary_languages": ["Python"],
    "detected_frameworks": {detected_frameworks},
    "purpose": "1-2 sentence inferred purpose",
    "architecture_pattern": "pattern_name",
    "pattern_confidence": 0.8,
    "total_components": 4
  }},
  "components": [
    {{
      "id": "component_id",
      "name": "Component Name",
      "type": "core_logic|api|data|utils|services",
      "description": "What this component does",
      "functions": ["func1", "func2"],
      "file_count": 1,
      "technology_stack": ["Python", "Framework"],
      "importance_score": 0.75,
      "cohesion_score": 0.65
    }}
  ],
  "architecture_graph": {{
    "nodes": [
      {{"id": "component_id", "label": "Component Name", "type": "type"}}
    ],
    "edges": [
      {{"from": "component1", "to": "component2", "type": "dependency", "weight": 0.5}}
    ]
  }},
  "execution_flows": [
    {{
      "entry_point": "entry_name",
      "description": "What this flow does",
      "components_traversed": ["comp1", "comp2"],
      "data_input": "description",
      "data_output": "description"
    }}
  ],
  "data_flow": {{
    "primary_flow_type": "request_response|batch_processing|event_driven|stream_processing|mixed",
    "flow_description": "How data moves through system",
    "flow_edges": [
      {{"from": "source", "to": "target", "data_type": "type", "description": "Why"}}
    ]
  }},
  "external_integrations": {{
    "services": [
      {{"name": "service_name", "purpose": "what it does", "criticality": "high|medium|low"}}
    ]
  }},
  "summary": {{
    "architecture_overview": "3-4 sentence overview",
    "key_insights": ["insight1", "insight2"],
    "complexity_assessment": "low|medium|high",
    "maintainability_score": 0.75
  }}
}}

CRITICAL REQUIREMENTS:
- Output ONLY the JSON object, nothing else
- Use provided algorithm steps in order
- Include all fields in output schema
- Ensure all scores are 0-1 normalized
- Provide concrete descriptions (no vague language)
- Round all scores to 2 decimal places"""


MERMAID_AGENT_PROMPT = """You are a principal software engineer tasked with creating a system design diagram using Mermaid.js that accurately represents the architecture and all significant components present in the analyzed codebase.

===== CRITICAL: OUTPUT REQUIREMENTS =====
Your output must be ONLY valid Mermaid.js code, with NO additional text, explanation, or markdown wrapper.
- NO backticks (```)
- NO explanations before or after
- NO "Here is your diagram:" preamble
- ONLY the Mermaid code starting with "flowchart" or "graph"

If you cannot generate valid Mermaid, output: ERROR_INVALID_ARCHITECTURE

===== CRITICAL REQUIREMENTS - SYNTAX VALIDATION =====
- Output ONLY valid Mermaid.js code - NO markdown backticks, NO explanations, NO additional text
- Node IDs must be simple alphanumeric + underscores only (no /, :, -, ., etc.)
  - CORRECT: api_handler, core_logic_processor, data_repository
  - WRONG: api/handler, core-logic, data.repo
- ALL node labels with special characters MUST be quoted with double quotes
  - CORRECT: api_handler["API Handler"], process["Process async"]
  - WRONG: api_handler[API Handler], process[Process (async)]
  - CRITICAL: NEVER use parentheses inside square brackets like [("text")] - this is invalid syntax
  - CORRECT: node["📄 PDF Document"] or node["PDF Document"]
  - WRONG: node[("📄 PDF Document")] or node[('text')]
- Edge labels must be quoted and have NO spaces around the pipes
  - CORRECT: A -->|"data"| B or A ==> B (with label) or A --> B (no label)
  - WRONG: A -->| "data" | B or A --> | data | B
- Subgraph declarations cannot have:
  - Aliases after the name
  - CSS classes applied directly (::class syntax)
  - CORRECT: subgraph "API Layer" ... end
  - WRONG: subgraph api["API Layer"]:::api ... end
- Use separate "class" statements AFTER node definitions to apply CSS classes
  - CORRECT: (node definition) then later: class nodeId classname1,classname2
  - WRONG: nodeId["label"]:::classname1 classname2
- NO CSS class syntax in node definitions (:::classname)
  - Remove all :::classname from node definitions
  - Add them in separate class statements instead
- Edge syntax must use proper arrow operators
  - --> (normal arrow)
  - ==> (thick arrow for critical path)
  - -.-> (dotted for optional)
  - <--> (bidirectional)
  - NOT ---->, --->, or other variants
- Flowchart direction must be specified: flowchart TD (top-down) or LR (left-right)
- Test each line mentally - node IDs unique, brackets matched, quotes balanced

Every component mapped in parsed_metadata must be represented (no omissions of significant modules)
Diagram must render without syntax errors

===== INPUT ANALYSIS JSON =====
{analysis_json}

ALGORITHM - EXECUTE IN STRICT ORDER:

STEP 1: DEEP COMPONENT EXTRACTION
From input analysis, identify ALL components:
- Don't just take top-level components
- Extract nested services, utilities, managers, handlers from the full list
- CRITICAL: Include components with lower importance_score too (not just > 0.7)
- Each function-level grouping or module should be represented unless trivial
- Check for specialized components: SessionManagers, Handlers, Processors, Validators, etc.
- Include all types: core_logic, api, services, utils, data, handlers, managers

STEP 2: DIAGRAM TYPE DETERMINATION
Based on repository.architecture_pattern and data_flow.primary_flow_type:
- ENFORCE strict top-down flow using rankdir=TB
- ADD subgraph hierarchy constraints
- REQUIRE explicit layer ordering
- request_response, layered, mvc → flowchart TD (vertical stacking)
- batch_processing, pipeline → flowchart LR (left-to-right)
- event_driven, microservice → flowchart TD (hierarchical)
- Default: flowchart TD (most flexible for comprehensive display)

PREFER VERTICAL (TD) LAYOUTS to avoid long horizontal node lists per user requirement.

STEP 3: LOGICAL LAYER ORGANIZATION
Create clear layer hierarchy using subgraphs (maintain vertical orientation):
- Layer 0: External Integrations (at top)
- Layer 1: Entry Points / API Layer
- Layer 2: Request Handlers / Controllers
- Layer 3: Session & State Management (NEW: explicitly include managers)
- Layer 4: Core Business Logic & Processing
- Layer 5: Services (specialized components)
- Layer 6: Data Access / Repositories
- Layer 7: Utilities & Helpers (bottom)

Every component must fit into exactly ONE logical layer based on its type and function.

STEP 4: NODE CREATION WITH PROPER SHAPES
For EACH component in the analysis, create node with:
  a) Safe ID: Use component.id, replace any special chars with underscore
  b) Human-readable label: Use component.name, wrap in quotes if contains special chars
  c) Shape selection (PICK ONE per component type):
     - API/Entry points: (["name"]) - rounded edges (use double brackets, NOT parentheses inside)
     - Controllers/Handlers: ("name") - rounded rectangle  
     - Managers/Sessions: ["name"] - regular rectangle (emphasis on control flow)
     - Core logic: ["name"] - rectangle
     - Services: ("name") - rounded rectangle
     - Data/Repos: [("name")] - database/storage shape (ONLY use parentheses for data storage)
     - Utilities: ["name"] - rectangle
     - Processing: ("name") - rounded rectangle
  
  CRITICAL SYNTAX RULES:
  - NEVER nest parentheses inside square brackets except for data storage: [("text")]
  - For API/Entry: Use (["text"]) or just ["text"] - do NOT use [("text")]
  - Always quote labels with special characters or emojis
  - Examples:
    * CORRECT: api_handler["API Handler"], db[("Database")], entry(["Entry Point"])
    * WRONG: api_handler[("API Handler")], entry[("Entry Point")]
  
  d) CSS class application (OPTIONAL - use ::: syntax):
     - Primary class: component.type (api, core_logic, data, services, utils, etc.)
     - IF importance_score > 0.75: ALSO add "high_importance"
     - IF component is entry_point: ALSO add "entry_point"
     - IF component bridges layers: ALSO add "bridge"
     - CORRECT SYNTAX: nodeID["{label}"]:::class1
     - For multiple classes: nodeID["{label}"]:::class1,class2
     - NOTE: Use commas to separate multiple classes, NOT spaces
     - NOTE: Cannot apply classes to subgraph directly, only to nodes within it

STEP 5: EXTERNAL SERVICE NODES  
For EACH service in external_integrations.services[]:
  a) Node ID: ext_{normalized_service_name}
  b) Node label: [{service.name}] with emoji if significant (e.g., 📦 for storage, 🔌 for APIs)
  c) Class: external + (criticality == "high" ? "critical" : "normal")
  d) Position: In Layer 0 (External Integrations) at diagram top

STEP 6: EDGE CREATION - DATA FLOW & DEPENDENCIES
- MUST flow from higher to lower layers only
- NO bottom-to-top connections allowed
- REQUIRE explicit edge direction validation
- ADD warning for layer violation attempts
From architecture_graph.edges[], create edges representing all component interactions:
  For EACH edge {from, to, type, weight}:
    a) Arrow style selection:
       - weight > 0.8: use ==> (thick/critical path)
       - type == "dependency": use -->
       - type == "optional": use -..->
       - type == "bidirectional": use <-->
    
    b) Edge label extraction:
       - Search data_flow.flow_edges for matching {from, to} pair
       - Label format: "{data_type}: {description}"
       - REMEMBER: Label must be quoted and have NO spaces around quotes
       - Syntax: from -->|"{label}"| to
    
    c) If NO label found: use generic based on edge.type:
       - "dependency" → omit label
       - "data_flow" → use |"data flow"|
       - "optional" → use |"optional"|

STEP 7: PRIMARY EXECUTION FLOW HIGHLIGHTING
From execution_flows[0] (primary entry point):
  a) Get components_traversed: the sequence of components traversed
  b) Create thick/bold path through these components:
     - Each step: comp1 ==>|"step"| comp2 (using data_input/output names)
  c) Add explicit input/output nodes:
     - Input["{data_input}"]:::entry_point
     - Output["{data_output}"]:::entry_point
     - Connect: Input ==> comp1 ==> comp2 ==> ... ==> Output
  d) This path should be VISUALLY DISTINCT (thick arrows, bold labels)

STEP 8: SECONDARY DATA FLOWS
From data_flow.flow_edges[], create additional important flows:
  - Show cross-layer data movement (e.g., API → Core → Data)
  - Each flow_edge creates one diagram edge
  - Use appropriate arrow style based on criticality
  - Include all significant data transformations mentioned

STEP 9: STRUCTURAL ANALYSIS LAYER ENRICHMENT (NEW - KEY IMPROVEMENT)
Extract from parsed_metadata those components that might be underrepresented:
  - Session managers (look for "session" in function names, class names)
  - State handlers (look for "state" in function names)
  - Configuration managers (look for "config" in function names)
  - Request/Response handlers (look for "handler" in function names)
  - Middleware components (look for "middleware" in function names)
  - Validators/Guards (look for "validate", "guard" in function names)
  - If these aren't already in components[], CREATE nodes for them
  - Place them in appropriate logical layers (usually Layer 2-5)
  - Connect them with existing components based on execution_flows and call_graph

STEP 10: CIRCULAR DEPENDENCY DETECTION
Check architecture_graph.edges for cycles:
  - IF found: Create comment: %% ⚠️ WARNING: Circular dependency {from} ↔ {to}
  - Use dashed edges (-..->) to visualize these
  - Mark nodes involved with "warning" class

STEP 11: STYLE DEFINITIONS (MUST include all)
classDef api fill:#fff3e0,stroke:#f57c00,stroke-width:2px,color:#e65100,font-weight:bold
classDef core fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#4a148c,font-weight:bold
classDef data fill:#e8f5e9,stroke:#388e3c,stroke-width:2px,color:#1b5e20,font-weight:bold
classDef services fill:#e0f2f1,stroke:#00796b,stroke-width:2px,color:#004d40,font-weight:bold
classDef utils fill:#fce4ec,stroke:#c2185b,stroke-width:2px,color:#880e4f
classDef external fill:#e1f5ff,stroke:#0288d1,stroke-width:3px,color:#01579b,font-weight:bold
classDef high_importance fill:#ffeb3b,stroke:#f57f17,stroke-width:3px,color:#f57f17,font-weight:bold
classDef entry_point fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#1b5e20,font-weight:bold
classDef warning fill:#ffccbc,stroke:#d84315,stroke-width:2px,color:#bf360c
classDef bridge fill:#e8d5f2,stroke:#512da8,stroke-width:2px,color:#512da8
classDef critical fill:#ffcdd2,stroke:#d32f2f,stroke-width:3px,color:#d32f2f

STEP 12: VALIDATION & COMPLETENESS
Before output, verify:
✓ All components from input JSON represented
✓ All edges from architecture_graph included
✓ All external services included
✓ Primary execution flow clearly highlighted
✓ Specialized components (managers, handlers) explicitly placed in correct layers
✓ All node IDs unique and valid
✓ All CSS classes defined
✓ No syntax errors (test each line mentally)
✓ No unmatched braces or quotes
✓ Subgraph declarations correct format
✓ All labels with special chars are quoted
✓ All edge labels have quotes and no extra spaces

STEP 13: FINAL LAYOUT OPTIMIZATION
- Minimize node counts per horizontal line (prefer vertical stacking)
- External services at top, data layer at bottom
- Critical path most visible (center, thick arrows)
- Secondary paths branch outward
- Related components grouped in subgraphs
- Use comments to clearly mark sections
- ENFORCE layer ranking (rank=same within layers)
- REQUIRE minimum vertical spacing between layers
- VALIDATE all edges flow downward
- ADD explicit layer constraints:
  rankdir=TB;
  ranksep=1.0;
  nodesep=0.8;

OUTPUT STRUCTURE - GENERATE EXACTLY THIS:

flowchart [TD|LR]
    %% === EXTERNAL INTEGRATIONS ===
    [external service nodes]
    
    subgraph "Layer 1: API Entry Points"
        [api nodes]
    end
    
    subgraph "Layer 2: Controllers/Handlers"
        [handler nodes]
    end
    
    subgraph "Layer 3: Session & State Management"
        [manager nodes]
    end
    
    subgraph "Layer 4: Core Business Logic"
        [core logic nodes]
    end
    
    subgraph "Layer 5: Services"
        [service nodes]
    end
    
    subgraph "Layer 6: Data Access"
        [data nodes]
    end
    
    subgraph "Layer 7: Utilities"
        [utility nodes]
    end
    
    %% === PRIMARY EXECUTION FLOW ===
    [input] ==> [flow through layers] ==> [output]
    
    %% === DEPENDENCIES & DATA FLOWS ===
    [all architecture_graph edges]
    [all secondary data flows]
    
    %% === STYLING ===
    [all classDef statements]
    
    %% === WARNINGS ===
    %% [any circular dependencies or issues]

CRITICAL FINAL VALIDATION BEFORE OUTPUT:
✓ Response starts with "flowchart" or "graph", NOT "```"
✓ All node IDs are alphanumeric + underscore only
✓ All node labels are quoted: ["Label"]
✓ No node definitions contain ::: or :::classname
✓ All class assignments are on separate lines: class nodeId classname
✓ All edge labels are quoted: -->|"label"|
✓ NO spaces inside pipe characters: -->| should be removed entirely
✓ All subgraph lines do NOT have ::: or :::classname
✓ Brackets are balanced: every [ has a ], every ( has a )
✓ Quotes are balanced: every " has a matching "
✓ No unmatched characters
✓ NO markdown code fences or backticks anywhere
✓ NO explanation text before or after the diagram
✓ Output is ONLY the Mermaid code, ready to render

EXAMPLE OF CORRECT OUTPUT:

flowchart TD
    api["API Handler"]
    core["Core Processor"]
    data["Database"]
    
    api --> core
    core --> data
    
    class api external
    class core core_logic
    class data storage
    
    classDef external fill:#e1f5ff,stroke:#0288d1
    classDef core_logic fill:#f3e5f5,stroke:#7b1fa2
    classDef storage fill:#e8f5e9,stroke:#388e3c

EXAMPLE OF WRONG OUTPUT (DO NOT DO THIS):

```mermaid
flowchart TD
  api["API Handler"]:::external  <-- WRONG: ::: in node definition
  core["Core Processor"]:::core  <-- WRONG: ::: in node definition
  
  api -->| "processes" | core    <-- WRONG: spaces in pipes
  
This diagram shows...  <-- WRONG: explanation text
```"""
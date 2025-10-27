# GitViz - GitHub Repository Visualization Tool 🚀

A Python application for analyzing and visualizing GitHub repositories. GitViz uses LangChain with Google's Gemini AI to intelligently extract code structure, build call graphs, trace execution flows, and generate detailed repository analysis reports.

## ✨ Features

- **GitHub Integration**: Direct GitHub API access via PyGithub (no cloning needed)
- **AI-Powered Analysis**: Google Gemini LLM for code understanding
- **LangChain Tool Calling**: For extensible code analysis
- **Call Graph Generation**: Function relationship mapping
- **Execution Flow Tracing**: Trace execution paths from entry points
- **Multi-Language Support**: Python native + LLM fallback for other languages
- **Mermaid Diagram Generation**: Visual flowchart diagrams with edge labels
- **Real-time Progress Streaming**: Server-Sent Events (SSE) for live progress updates
- **Interactive Visualization**: 
  - Zoom & pan controls for diagram navigation
  - Diagram size scaling (0.5x to 3.0x)
  - Large text (34px) for readability
  - Centered diagram view
- **MongoDB Integration**: Persistent storage for analyses
- **Web Dashboard**: React frontend for easy repository analysis
- **Statistics Tracking**: Total files, functions, classes, and imports

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/Mildsauce9/gitviz.git
cd gitviz

# Option 1: Using Poetry (Recommended)
poetry install

# Option 2: Using pip
pip install -r requirements.txt
```

### Configuration

Create a `.env` file:
<br> Follow `.env.example` 


## 📊 Project Structure

```
gitviz/
├── backend/
│   ├── agents/                          
│   │   ├── __init__.py
│   │   ├── analyzer_agent.py            
│   │   └── mermaid_code_agent.py        
│   ├── api/
│   │   ├── __init__.py
│   │   └── main.py                      
│   ├── core/                            
│   │   ├── __init__.py
│   │   ├── database.py                  
│   │   └── models.py                    
│   ├── llm/                             
│   │   ├── __init__.py
│   │   ├── client.py                    
│   │   ├── mermaid_fixer.py             
│   │   ├── mermaid_validator.py         
│   │   ├── prompts.py                   
│   │   ├── schema.py                    
│   │   └── tools.py                     
│   ├── repositories/                    
│   │   ├── __init__.py
│   │   ├── analysis_repository.py
│   │   ├── base_repository.py
│   │   ├── parsed_metadata_repository.py
│   │   └── repository_repository.py
│   ├── routes/                          
│   │   ├── __init__.py
│   │   ├── analysis.py                  
│   │   ├── health.py                    
│   │   ├── parsed_metadata.py           
│   │   ├── repositories.py              
│   │   └── test_stream.py               
│   ├── services/                        
│   │   ├── __init__.py
│   │   ├── analysis_service.py
│   │   ├── base_service.py
│   │   ├── parsed_metadata_service.py
│   │   └── repository_service.py
│   ├── tools/                           
│   │   ├── __init__.py
│   │   └── parse_ast.py                 
│   ├── utils/                           
│   │   ├── __init__.py
│   │   ├── config.py                    
│   │   ├── debug_logger.py              
│   │   ├── logger.py                    
│   │   ├── parser.py                    
│   │   └── validation.py                
│   ├── scripts/                         
│   │   ├── cleanup_gitviz.py            
│   │   └── __init__.py
│   ├── cli_main.py                      
│   ├── main.py                          
│   └── __init__.py
│
├── frontend/
│   ├── public/                          
│   │   └── index.html
│   ├── src/
│   │   ├── components/                  
│   │   ├── pages/
│   │   │   ├── LandingPage.js          
│   │   │   ├── LandingPage.css
│   │   │   ├── ResultsPage.js          
│   │   │   ├── ResultsPage.css         
│   │   │   └── TestStreamPage.js       
│   │   ├── services/
│   │   │   └── api.js                  
│   │   ├── styles/                      
│   │   ├── App.js                       
│   │   └── index.js                     
│   ├── package.json
│   ├── package-lock.json
│   └── README.md
├── debug_output/                        
│   ├── [repository_owner]_[repo_name]/
│   │   ├── diagram_generation_*.txt
│   │   ├── *_MERMAID_ORIGINAL.mmd
│   │   ├── *_MERMAID_FIXED.mmd
│   │   └── *_VALIDATION.txt
│   └── ...
├── output/                              
│   ├── [repository_owner]_[repo_name]/
│   │   ├── analysis.json
│   │   └── diagram.mmd
│   └── ...                               
├── .env.example                         
├── .gitignore
├── pyproject.toml                       
├── requirements.txt                     
├── setup.sh
├── start.sh
├── README.md                            
├── BACKEND_REORGANIZATION.md            
├── IMPORT_STRUCTURE.md                  
├── PROGRESS_BAR_DEBUGGING.md             
└── VISUAL_GUIDE.md                      
```

## 🧪 Testing & Running

### Backend

```bash
# Install dependencies
pip install -r requirements.txt

# Start MongoDB (if using Docker)
docker run -d -p 27017:27017 --name mongodb mongo:latest

# Or use Homebrew (macOS)
brew services start mongodb-community

# Run the server
python backend/main.py

# Or via CLI
python backend/cli_main.py
```

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm start

# Build for production
npm build
```

### Using the Application

1. Start the backend server (runs on `http://localhost:8000`)
2. Start the frontend (runs on `http://localhost:3000`)
3. Enter a GitHub repository (e.g., `owner/repo`)
4. Watch real-time progress streaming
5. View interactive Mermaid diagram with zoom/scale controls
6. Check statistics and summary tabs

## 🔧 Configuration

### Environment Variables

```env
# Required
GEMINI_API_KEY=your-google-api-key

# Optional
GITHUB_TOKEN=your-github-personal-token
LOG_LEVEL=INFO
DEBUG=false
```

### Python Version

- Minimum: Python 3.9
- Recommended: Python 3.10+

## 🏗️ Architecture

```
Frontend (React)
    ↓
API Routes (FastAPI)
    ├─ /repositories (Stream SSE)
    ├─ /analysis
    ├─ /parsed_metadata
    └─ /health
    ↓
Services Layer
    ├─ RepositoryService
    ├─ AnalysisService
    ├─ ParsedMetadataService
    └─ AnalysisRepository
    ↓
Analyzer Agent
    ├─ Parser Agent (parse_ast.py)
    │   ├─ Python AST parsing
    │   └─ LLM fallback for non-Python
    └─ Mermaid Code Agent
        ├─ LLM diagram generation
        └─ Mermaid validation/fixing
    ↓
LLM Client (LangChain/Gemini)
    ├─ Tool System
    └─ Schema Definitions
    ↓
MongoDB
    ├─ Repositories
    ├─ Analysis Results
    └─ Parsed Metadata
    ↓
Frontend Results Page
    ├─ Diagram View (with zoom/scale controls)
    ├─ Summary Tab
    └─ Statistics Tab
```

## 🚨 Troubleshooting

### ImportError for LangChain
```bash
pip install langchain-google-genai langchain-core
```

### GEMINI_API_KEY not found
```bash
export GEMINI_API_KEY=your-key-here
# or add to .env file
```

### Async runtime errors
Ensure using `await` or `asyncio.run()`:

```python
# Correct
response = await client.call_tool(...)
# or
response = asyncio.run(client.call_tool(...))
```

See **LANGCHAIN_INTEGRATION.md** for more troubleshooting.

## 🤝 Contributing

### Adding Custom Tools

1. Read **EXTENDING_TOOLS.md**
2. Add method to `CodeAnalysisTools` in `llm/tools.py`
3. Add definition to `create_tool_definitions()`
4. Write tests in `tests/test_langchain_integration.py`
5. Update documentation

### Reporting Issues

Include:
- Python version
- Error message with traceback
- Reproduction steps
- Environment info (`.env` without secrets)

## 📚 Key Technologies

### Backend
- **Framework**: FastAPI (async web framework)
- **LLM**: Google Gemini API with LangChain
- **GitHub**: PyGithub for repository access
- **Code Analysis**: Python AST + LLM fallback
- **Database**: MongoDB with Motor (async driver)
- **Async**: asyncio for concurrent operations
- **Streaming**: Server-Sent Events (SSE)
- **Logging**: Python logging with debug utilities

### Frontend
- **Framework**: React 18.2.0
- **Routing**: React Router v6
- **HTTP**: Axios for API calls
- **Diagrams**: Mermaid.js 10.6.1
- **Streaming**: EventSource for SSE
- **Styling**: CSS3

### DevOps
- **Dependency Management**: Poetry, pip
- **Database**: MongoDB Community
- **Configuration**: python-dotenv

## 🎯 Roadmap

- [x] Web dashboard for visualization
- [x] Mermaid diagram generation with edge labels
- [x] Real-time progress streaming (SSE)
- [x] Interactive diagram controls (zoom, scale, pan)
- [x] Statistics tracking (files, functions, classes, imports)
- [ ] Support for more languages (JavaScript, Java, Go)
- [ ] Cached analysis results
- [ ] Dependency tree export
- [ ] Performance metrics
- [ ] Multi-repository analysis
- [ ] Dark mode for frontend
- [ ] Export diagrams as PNG/SVG

## 📄 License

[Add your license here]

## 👨‍💻 Author

[Your name/organization]

## 📞 Support

- **Documentation : See `/docs` directory
- **Examples : See `examples_langchain.py`
- **Issues : Check logs in `/logs` directory
- **Tests : See `tests/` directory

## 🎓 Learning Resources

1. Start with **LANGCHAIN_QUICKSTART.md** (5 min)
2. Run `poetry run python examples_langchain.py` (5 min)
3. Read **LANGCHAIN_INTEGRATION.md** (20 min)
4. Explore `llm/tools.py` for tool implementation
5. Check `tests/test_langchain_integration.py` for patterns

## ✅ Status

- ✅ GitHub repository analysis working
- ✅ Call graph generation functional
- ✅ Mermaid diagram generation with edge labels
- ✅ LangChain integration complete
- ✅ FastAPI backend with MongoDB
- ✅ React frontend with interactive diagrams
- ✅ Real-time progress streaming (SSE)
- ✅ Zoom and scale controls
- ✅ Statistics tracking (files, functions, classes, imports)
- ✅ Multi-language support (Python + LLM fallback)
- ✅ Production ready 🚀

---

**Last Updated**: October 27, 2025  
**Version**: 2.0.0  
**Status**: Production Ready 🚀
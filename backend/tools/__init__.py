"""GitHub API tools for repository access and AST parsing"""
import logging
from typing import List, Optional, Dict, Tuple
from pathlib import Path
from github import Github, GithubException
from github.Repository import Repository
from .parse_ast import ParseAst



logger = logging.getLogger(__name__)


class GitHubReader:
    """Read files from GitHub repositories using PyGithub"""
    
    def __init__(self, access_token: Optional[str] = None):
        """
        Initialize GitHub reader
        
        Args:
            access_token: GitHub personal access token (optional, uses public API if not provided)
        """
        self.gh = Github(access_token) if access_token else Github()
        self.repo: Optional[Repository] = None
    
    def connect_to_repo(self, repo_url: str) -> Repository:
        """
        Connect to a GitHub repository
        
        Args:
            repo_url: GitHub repository URL (e.g., 'owner/repo' or full URL)
            
        Returns:
            PyGithub Repository object
        """
        # Handle both URL formats
        if "github.com/" in repo_url:
            # Extract owner/repo from URL
            parts = repo_url.split("github.com/")[-1].rstrip(".git")
            repo_url = parts
        
        try:
            self.repo = self.gh.get_repo(repo_url)
            logger.info(f"Connected to repository: {repo_url}")
            return self.repo
        except GithubException as e:
            logger.error(f"Failed to connect to repository {repo_url}: {e}")
            raise
    
    async def read(self, file_path: str) -> str:
        """
        Read file content from connected repository
        
        Args:
            file_path: Path to file in repository
            
        Returns:
            File content as string
        """
        if not self.repo:
            raise ValueError("Not connected to repository. Call connect_to_repo first.")
        
        try:
            content_file = self.repo.get_contents(file_path)
            if isinstance(content_file, list):
                raise ValueError(f"Path {file_path} is a directory, not a file")
            return content_file.decoded_content.decode("utf-8")
        except GithubException as e:
            logger.error(f"Failed to read {file_path}: {e}")
            return ""
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            return ""
    
    async def list_files(
        self, 
        extensions: List[str] = None, 
        max_files: int = 100
    ) -> List[str]:
        """
        List all code files in the repository
        
        Args:
            extensions: File extensions to include (e.g., ['.py', '.js'])
            max_files: Maximum number of files to return
            
        Returns:
            List of file paths
        """
        if not self.repo:
            raise ValueError("Not connected to repository. Call connect_to_repo first.")
        
        if extensions is None:
            extensions = [".py", ".js", ".ts", ".java", ".go", ".rb", ".php"]
        
        files = []
        
        def traverse(path: str = ""):
            """Recursively traverse repository"""
            if len(files) >= max_files:
                return
            
            try:
                contents = self.repo.get_contents(path)
                if not isinstance(contents, list):
                    contents = [contents]
                
                for item in contents:
                    if len(files) >= max_files:
                        break
                    
                    # Skip hidden files and common non-code directories
                    if item.name.startswith(".") or item.name in ["node_modules", ".git", "__pycache__"]:
                        continue
                    
                    if item.type == "dir":
                        traverse(item.path)
                    elif item.type == "file":
                        if any(item.path.endswith(ext) for ext in extensions):
                            files.append(item.path)
            except GithubException as e:
                logger.warning(f"Error accessing path {path}: {e}")
        
        traverse()
        logger.info(f"Found {len(files)} code files in repository")
        return files
    
    def get_repo_info(self) -> Dict:
        """Get basic repository information"""
        if not self.repo:
            raise ValueError("Not connected to repository")
        
        return {
            "name": self.repo.name,
            "url": self.repo.html_url,
            "description": self.repo.description,
            "language": self.repo.language,
            "stars": self.repo.stargazers_count,
            "forks": self.repo.forks_count,
        }


class LanguageDetector:
    """Detect programming language from file extension"""
    
    LANGUAGE_MAP = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".jsx": "javascript",
        ".java": "java",
        ".go": "go",
        ".rb": "ruby",
        ".php": "php",
        ".cs": "csharp",
        ".rs": "rust",
        ".cpp": "cpp",
        ".c": "c",
        ".h": "c",
        ".sh": "bash",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".json": "json",
        ".xml": "xml",
    }
    
    @staticmethod
    async def detect(file_path: str) -> str:
        """
        Detect language from file path
        
        Args:
            file_path: Path to the file
            
        Returns:
            Language identifier (e.g., 'python', 'javascript')
        """
        ext = Path(file_path).suffix.lower()
        language = LanguageDetector.LANGUAGE_MAP.get(ext, "unknown")
        return language
    
    @staticmethod
    async def get_supported_languages() -> List[str]:
        """Get list of supported languages"""
        return list(set(LanguageDetector.LANGUAGE_MAP.values()))

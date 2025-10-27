"""GitHub API tools for repository access and AST parsing"""
import logging
import re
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
        self.access_token = access_token
        self.repo: Optional[Repository] = None
        logger.info(f"GitHubReader initialized: token_present={bool(access_token)}")
    
    def connect_to_repo(self, repo_url: str) -> Repository:
        """
        Connect to a GitHub repository
        
        Args:
            repo_url: GitHub repository URL (e.g., 'owner/repo' or full URL)
            
        Returns:
            PyGithub Repository object
        """
        logger.info(f"Attempting to connect to repository: {repo_url}")
        
        # Validate and normalize the URL
        if not repo_url or not isinstance(repo_url, str):
            error_msg = f"Invalid repo_url: must be a non-empty string. Got: {type(repo_url).__name__}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Handle both URL formats
        if "github.com/" in repo_url:
            # Extract owner/repo from URL
            try:
                parts = repo_url.split("github.com/")[-1].rstrip(".git").strip("/")
                if not parts or "/" not in parts:
                    error_msg = f"Invalid GitHub URL format: {repo_url}. Expected owner/repo or https://github.com/owner/repo"
                    logger.error(error_msg)
                    raise ValueError(error_msg)
                repo_url = parts
                logger.info(f"Parsed GitHub URL to owner/repo format: {repo_url}")
            except Exception as e:
                logger.error(f"Failed to parse GitHub URL: {e}")
                raise
        
        # Validate owner/repo format (should have exactly one slash)
        if repo_url.count("/") != 1:
            error_msg = f"Invalid owner/repo format: {repo_url}. Expected 'owner/repo' (exactly one slash)."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        owner, repo = repo_url.split("/")
        if not owner or not repo:
            error_msg = f"Invalid owner/repo: owner='{owner}', repo='{repo}'. Both must be non-empty."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Validate owner and repo names (basic alphanumeric + hyphen/underscore)
        valid_name_pattern = r'^[a-zA-Z0-9_-]+$'
        if not re.match(valid_name_pattern, owner):
            error_msg = f"Invalid owner name: '{owner}'. Must contain only alphanumeric, hyphen, or underscore."
            logger.error(error_msg)
            raise ValueError(error_msg)
        if not re.match(valid_name_pattern, repo):
            error_msg = f"Invalid repo name: '{repo}'. Must contain only alphanumeric, hyphen, or underscore."
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        try:
            logger.info(f"Calling GitHub API to get repository: {repo_url} (token_present={bool(self.access_token)})")
            self.repo = self.gh.get_repo(repo_url)
            logger.info(f"✓ Successfully connected to repository: {repo_url}")
            return self.repo
        except GithubException as e:
            # Log detailed error info
            status_code = getattr(e, 'status', 'unknown')
            error_data = getattr(e, 'data', {})
            logger.error(f"GitHub API error (status={status_code}): {e}")
            logger.error(f"Error details: {error_data}")
            
            # Try case-insensitive retry if initial attempt fails with 404
            if status_code == 404 and "/" in repo_url:
                logger.info(f"Got 404 for {repo_url}, attempting case-insensitive retry...")
                owner_orig, repo_orig = repo_url.split("/")
                
                # Try with different case variations
                case_variations = [
                    f"{owner_orig}/{repo_orig}",  # original
                    f"{owner_orig.lower()}/{repo_orig.lower()}",  # all lowercase
                    f"{owner_orig.capitalize()}/{repo_orig.capitalize()}",  # title case
                ]
                
                for variation in case_variations:
                    if variation == repo_url:  # Skip already tried
                        continue
                    try:
                        logger.info(f"Retrying with case variation: {variation}")
                        self.repo = self.gh.get_repo(variation)
                        logger.info(f"✓ Successfully connected with variation: {variation}")
                        return self.repo
                    except GithubException as retry_err:
                        logger.debug(f"Case variation {variation} also failed: {retry_err}")
                        continue
            
            # Provide context based on status code
            if status_code == 404:
                # Could be repo not found OR missing token for private repo
                additional_info = ""
                if not self.access_token:
                    additional_info = " (Hint: No GitHub token provided. If repo is private, you need a token with 'repo' scope.)"
                error_msg = f"Repository not found: {repo_url}{additional_info}"
            elif status_code == 401:
                error_msg = "GitHub authentication failed. Please check your access token."
            elif status_code == 403:
                error_msg = "GitHub rate limit exceeded or insufficient permissions. Please check your token permissions."
            else:
                error_msg = f"GitHub API error (status {status_code}): {str(e)}"
            
            logger.error(error_msg)
            raise ValueError(error_msg) from e
    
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

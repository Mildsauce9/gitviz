"""Configuration management for the gitviz application"""
import os
from typing import Optional
from dotenv import load_dotenv


# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration"""
    
    # GitHub Configuration
    GITHUB_TOKEN: Optional[str] = os.getenv("GITHUB_TOKEN")
    GITHUB_API_RATE_LIMIT = 60  # requests per minute for unauthenticated
    
    # Gemini Configuration
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = "gemini-pro"
    
    # MongoDB Configuration
    MONGODB_URI: str = os.getenv(
        "MONGODB_URI", 
        "mongodb://localhost:27017"
    )
    MONGODB_DB_NAME: str = os.getenv("MONGODB_DB_NAME", "gitviz")
    
    # Logging Configuration
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    LOG_FILE = os.getenv("LOG_FILE", "gitviz.log")
    
    # Repository Analysis Configuration
    MAX_FILES_TO_ANALYZE = int(os.getenv("MAX_FILES_TO_ANALYZE", "100"))
    SUPPORTED_EXTENSIONS = [".py", ".js", ".ts", ".java", ".go", ".rb", ".php"]
    
    # LLM Configuration
    LLM_TEMPERATURE = 0.1
    LLM_MAX_TOKENS = 2048
    
    # API Configuration
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", "8000"))
    API_RELOAD = os.getenv("API_RELOAD", "False").lower() == "true"
    
    @classmethod
    def validate(cls) -> bool:
        """Validate that all required configuration is set"""
        if not cls.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY environment variable is not set")
        if not cls.MONGODB_URI:
            raise ValueError("MONGODB_URI environment variable is not set")
        return True

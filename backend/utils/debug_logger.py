"""
Debug logging and local file storage for LLM responses
"""

import json
import logging
from pathlib import Path
from datetime import datetime
import os

logger = logging.getLogger(__name__)

# Debug output directory - store locally during testing
DEBUG_DIR = Path("/Users/kailashr/Documents/Personal Projects/gitviz/debug_output")
DEBUG_DIR.mkdir(parents=True, exist_ok=True)


def log_llm_request(stage: str, prompt: str, repo_name: str = "test") -> str:
    """
    Log LLM request to local file for debugging
    
    Args:
        stage: Phase name (parse, analyze, diagram)
        prompt: The prompt being sent to LLM
        repo_name: Repository name for organizing logs
        
    Returns:
        Path to the log file
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_dir = DEBUG_DIR / repo_name
    repo_dir.mkdir(parents=True, exist_ok=True)
    
    filename = repo_dir / f"{stage}_{timestamp}_REQUEST.txt"
    
    with open(filename, "w") as f:
        f.write(f"=== LLM REQUEST ===\n")
        f.write(f"Stage: {stage}\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Repository: {repo_name}\n")
        f.write(f"\n=== PROMPT ===\n")
        f.write(prompt[:5000])  # First 5000 chars
        if len(prompt) > 5000:
            f.write(f"\n... (truncated, total length: {len(prompt)} chars)")
    
    logger.info(f"LLM request logged to {filename}")
    return str(filename)


def log_llm_response(stage: str, response: str, repo_name: str = "test") -> str:
    """
    Log LLM response to local file for debugging
    
    Args:
        stage: Phase name (parse, analyze, diagram)
        response: The response from LLM
        repo_name: Repository name for organizing logs
        
    Returns:
        Path to the log file
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_dir = DEBUG_DIR / repo_name
    repo_dir.mkdir(parents=True, exist_ok=True)
    
    filename = repo_dir / f"{stage}_{timestamp}_RESPONSE.txt"
    
    with open(filename, "w") as f:
        f.write(f"=== LLM RESPONSE ===\n")
        f.write(f"Stage: {stage}\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Repository: {repo_name}\n")
        f.write(f"Response Length: {len(response)} chars\n")
        f.write(f"\n=== CONTENT ===\n")
        f.write(response)
    
    logger.info(f"LLM response logged to {filename}")
    return str(filename)


def log_mermaid_code(code: str, stage: str, repo_name: str = "test", is_fixed: bool = False) -> str:
    """
    Log Mermaid code to local file for debugging
    
    Args:
        code: The Mermaid code
        stage: Phase name
        repo_name: Repository name
        is_fixed: Whether this is fixed or original
        
    Returns:
        Path to the log file
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_dir = DEBUG_DIR / repo_name
    repo_dir.mkdir(parents=True, exist_ok=True)
    
    filename_type = "MERMAID_FIXED" if is_fixed else "MERMAID_ORIGINAL"
    filename = repo_dir / f"{stage}_{timestamp}_{filename_type}.mmd"
    
    with open(filename, "w") as f:
        f.write(code)
    
    logger.info(f"Mermaid code logged to {filename}")
    return str(filename)


def log_error(error_msg: str, stage: str, repo_name: str = "test", exception: Exception = None) -> str:
    """
    Log errors to local file for debugging
    
    Args:
        error_msg: Error message
        stage: Phase name
        repo_name: Repository name
        exception: Optional exception object
        
    Returns:
        Path to the log file
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_dir = DEBUG_DIR / repo_name
    repo_dir.mkdir(parents=True, exist_ok=True)
    
    filename = repo_dir / f"{stage}_{timestamp}_ERROR.txt"
    
    with open(filename, "w") as f:
        f.write(f"=== ERROR LOG ===\n")
        f.write(f"Stage: {stage}\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Repository: {repo_name}\n")
        f.write(f"\n=== ERROR MESSAGE ===\n")
        f.write(error_msg)
        
        if exception:
            f.write(f"\n\n=== EXCEPTION ===\n")
            f.write(f"{type(exception).__name__}: {str(exception)}")
            f.write(f"\n\n=== TRACEBACK ===\n")
            import traceback
            f.write(traceback.format_exc())
    
    logger.error(f"Error logged to {filename}")
    return str(filename)


def log_validation_result(
    is_valid: bool, 
    error_msg: str, 
    code: str, 
    stage: str, 
    repo_name: str = "test"
) -> str:
    """
    Log validation results to file
    
    Args:
        is_valid: Whether validation passed
        error_msg: Validation error message if any
        code: The code that was validated
        stage: Phase name
        repo_name: Repository name
        
    Returns:
        Path to the log file
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_dir = DEBUG_DIR / repo_name
    repo_dir.mkdir(parents=True, exist_ok=True)
    
    filename = repo_dir / f"{stage}_{timestamp}_VALIDATION.txt"
    
    with open(filename, "w") as f:
        f.write(f"=== VALIDATION RESULT ===\n")
        f.write(f"Stage: {stage}\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Repository: {repo_name}\n")
        f.write(f"Valid: {is_valid}\n")
        
        if error_msg:
            f.write(f"\n=== VALIDATION ERROR ===\n")
            f.write(error_msg)
        
        f.write(f"\n\n=== CODE (first 3000 chars) ===\n")
        f.write(code[:3000])
        if len(code) > 3000:
            f.write(f"\n... (truncated, total length: {len(code)} chars)")
    
    logger.info(f"Validation result logged to {filename}")
    return str(filename)


def clear_old_logs(days: int = 1) -> int:
    """
    Clear old debug logs older than specified days
    
    Args:
        days: Delete logs older than this many days
        
    Returns:
        Number of files deleted
    """
    import time
    
    cutoff_time = time.time() - (days * 86400)
    deleted_count = 0
    
    for file in DEBUG_DIR.rglob("*"):
        if file.is_file() and os.path.getmtime(file) < cutoff_time:
            file.unlink()
            deleted_count += 1
    
    logger.info(f"Cleared {deleted_count} debug log files older than {days} days")
    return deleted_count


def print_debug_summary(repo_name: str = "test") -> str:
    """
    Print summary of all debug logs for a repository
    
    Args:
        repo_name: Repository name
        
    Returns:
        Summary string
    """
    repo_dir = DEBUG_DIR / repo_name
    
    if not repo_dir.exists():
        return f"No debug logs found for {repo_name}"
    
    files = sorted(repo_dir.glob("*"))
    
    summary = f"\n=== DEBUG LOGS FOR {repo_name} ===\n"
    summary += f"Total files: {len(files)}\n"
    summary += f"Location: {repo_dir}\n\n"
    
    for file in files:
        size_kb = file.stat().st_size / 1024
        summary += f"  - {file.name} ({size_kb:.1f} KB)\n"
    
    summary += f"\nOpen directory in Finder: {repo_dir}\n"
    
    return summary

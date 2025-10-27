"""Utility functions for parsing and processing data"""
import json
from typing import Any, Dict
from bson import ObjectId
from datetime import datetime


def convert_to_json_serializable(obj: Any) -> Any:
    """
    Convert MongoDB objects to JSON-serializable format
    
    Args:
        obj: Object to convert (can be dict, list, ObjectId, datetime, etc.)
        
    Returns:
        JSON-serializable version of the object
    """
    if isinstance(obj, ObjectId):
        return str(obj)
    elif isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {key: convert_to_json_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_json_serializable(item) for item in obj]
    elif isinstance(obj, bytes):
        return obj.decode('utf-8')
    else:
        return obj


def save_json(data: Any, file_path: str) -> None:
    """
    Save data to JSON file
    
    Args:
        data: Data to save
        file_path: Path to save file
    """
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=2, default=str)


def load_json(file_path: str) -> Dict:
    """
    Load data from JSON file
    
    Args:
        file_path: Path to JSON file
        
    Returns:
        Loaded data
    """
    with open(file_path, 'r') as f:
        return json.load(f)


def format_metadata_for_display(data: Dict) -> str:
    """
    Format metadata for console display
    
    Args:
        data: Metadata dictionary
        
    Returns:
        Formatted string
    """
    output = []
    output.append("=" * 80)
    output.append("REPOSITORY ANALYSIS RESULTS")
    output.append("=" * 80)
    
    repo_info = data.get("repository", {})
    output.append(f"\nRepository: {repo_info.get('name')}")
    output.append(f"URL: {repo_info.get('url')}")
    output.append(f"Total Files Analyzed: {repo_info.get('total_files')}")
    output.append(f"Entry Points: {', '.join(repo_info.get('entry_points', []))}")
    output.append(f"Primary Language: {repo_info.get('language')}")
    output.append(f"Description: {repo_info.get('description')}")
    
    files = data.get("files", [])
    output.append(f"\nFiles Analyzed: {len(files)}")
    for file_info in files[:5]:  # Show first 5
        output.append(f"  - {file_info.get('path')}")
        output.append(f"    Classes: {len(file_info.get('classes', []))}, Functions: {len(file_info.get('functions', []))}")
    
    if len(files) > 5:
        output.append(f"  ... and {len(files) - 5} more files")
    
    call_graph = data.get("call_graph", {})
    output.append(f"\nCall Graph: {len(call_graph)} functions tracked")
    
    flows = data.get("execution_flows", [])
    output.append(f"\nExecution Flows: {len(flows)} entry points traced")
    
    output.append("=" * 80)
    return "\n".join(output)

#!/usr/bin/env python3
"""Quick test script for GitHubReader error handling"""
import asyncio
import sys
from backend.tools import GitHubReader

# Test cases
test_cases = [
    ("pallets/flask", "✓ Should succeed - public repo"),
    ("owner/nonexistent-repo-xyz-9999", "✗ Should fail with 404 - nonexistent repo"),
    ("invalid/name/format", "✗ Should fail - too many slashes"),
    ("", "✗ Should fail - empty URL"),
    ("https://github.com/pallets/flask", "✓ Should succeed - full URL format"),
    ("https://github.com/owner/nonexistent-xyz-9999", "✗ Should fail - full URL format with 404"),
]

async def main():
    print("=" * 70)
    print("GitHubReader Error Handling Tests")
    print("=" * 70)
    
    for repo_url, description in test_cases:
        print(f"\nTest: {description}")
        print(f"  Input: {repo_url!r}")
        
        reader = GitHubReader(access_token=None)  # No token (public API)
        
        try:
            result = reader.connect_to_repo(repo_url)
            print(f"  ✓ SUCCESS: Connected to {result.full_name}")
        except ValueError as e:
            print(f"  ✗ ValueError: {e}")
        except Exception as e:
            print(f"  ✗ {type(e).__name__}: {e}")
    
    print("\n" + "=" * 70)
    print("Tests complete. Check logs for detailed output.")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(main())

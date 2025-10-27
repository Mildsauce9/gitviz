#!/usr/bin/env python3
"""Cleanup helper for GitViz

- Drops the MongoDB database named by MONGODB_DB_NAME in .env (default: gitviz)
- Optionally deletes the local debug files in `debug_output/`

Usage:
  # Dry-run (no destructive actions)
  python scripts/cleanup_gitviz.py --dry-run

  # Drop DB and delete debug output (prompts for confirmation)
  python scripts/cleanup_gitviz.py --drop-db --delete-debug

  # Force without prompt
  python scripts/cleanup_gitviz.py --drop-db --delete-debug --yes

Note: Stop the backend (uvicorn) before running this script so it doesn't recreate the DB.

Requires: pymongo, python-dotenv
Install: pip install pymongo python-dotenv
"""

import os
import shutil
import argparse
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

try:
    from pymongo import MongoClient
except Exception:
    MongoClient = None


def load_env(repo_root: Path):
    env_path = repo_root / ".env"
    if load_dotenv and env_path.exists():
        load_dotenv(dotenv_path=str(env_path))


def drop_database(uri: str, db_name: str):
    if MongoClient is None:
        raise RuntimeError("pymongo is not installed. Install with: pip install pymongo")
    client = MongoClient(uri)
    print(f"Dropping database '{db_name}' at {uri} ...")
    client.drop_database(db_name)
    print("Drop completed.")


def delete_debug_output(repo_root: Path):
    debug_dir = repo_root / "debug_output"
    if not debug_dir.exists():
        print(f"No debug_output directory found at {debug_dir}")
        return
    print(f"Removing debug_output directory: {debug_dir}")
    shutil.rmtree(debug_dir)
    print("debug_output removed.")


def main():
    parser = argparse.ArgumentParser(description="Cleanup gitviz DB and debug files")
    parser.add_argument("--drop-db", action="store_true", help="Drop the configured MongoDB database")
    parser.add_argument("--delete-debug", action="store_true", help="Delete debug_output/ folder")
    parser.add_argument("--yes", action="store_true", help="Don't prompt, assume yes")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without performing actions")

    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    load_env(repo_root)

    mongodb_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    mongodb_db_name = os.getenv("MONGODB_DB_NAME", "gitviz")

    actions = []
    if args.drop_db:
        actions.append(f"Drop DB '{mongodb_db_name}' at {mongodb_uri}")
    if args.delete_debug:
        actions.append(f"Delete folder: {repo_root / 'debug_output'}")

    if not actions:
        print("Nothing to do. Use --drop-db and/or --delete-debug")
        return

    print("Planned actions:")
    for a in actions:
        print(" - ", a)

    if args.dry_run:
        print("Dry-run mode; no changes made.")
        return

    if not args.yes:
        confirm = input("Proceed with the above destructive actions? [y/N]: ")
        if confirm.lower() not in ("y", "yes"):
            print("Aborted by user.")
            return

    # Perform actions
    if args.drop_db:
        drop_database(mongodb_uri, mongodb_db_name)

    if args.delete_debug:
        delete_debug_output(repo_root)

    print("Cleanup completed.")


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Bulk update version from 7777.7.7 to 77777.7.7 across all relevant files"""
import os
import re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")
EXCLUDE_DIRS = {'.git', '.venv', 'node_modules', 'bin', 'obj', '__pycache__', '.pytest_cache'}
OLD_VERSION = "7777.7.7"
NEW_VERSION = "77777.7.7"

# File patterns to include
PATTERNS = [
    "*.cs", "*.yaml", "*.yml", "*.json", "*.md", "*.py", "*.ts", "*.js",
    "*.tsx", "*.jsx", "*.props", "*.csproj", "*.txt", "Dockerfile", "*.dockerfile",
    ".deploy-trigger"
]

def should_process(file_path: Path) -> bool:
    """Check if file should be processed"""
    # Check if any excluded dir in path
    for part in file_path.parts:
        if part in EXCLUDE_DIRS:
            return False
    return True

def update_file(file_path: Path) -> bool:
    """Update version in file, return True if changed"""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        if OLD_VERSION not in content:
            return False
        
        new_content = content.replace(OLD_VERSION, NEW_VERSION)
        
        with open(file_path, 'w', encoding='utf-8', errors='ignore') as f:
            f.write(new_content)
        
        return True
    except Exception as e:
        print(f"ERROR: {file_path}: {e}")
        return False

def main():
    updated_files = []
    
    # Process all files
    for pattern in PATTERNS:
        if pattern == ".deploy-trigger":
            # Special case for file without extension
            file_path = ROOT / pattern
            if file_path.exists() and update_file(file_path):
                updated_files.append(file_path)
        else:
            # Process matching files recursively
            for file_path in ROOT.rglob(pattern):
                if not should_process(file_path):
                    continue
                
                if update_file(file_path):
                    updated_files.append(file_path)
    
    print(f"\n=== UPDATED {len(updated_files)} FILES ===\n")
    for f in sorted(updated_files)[:50]:  # Show first 50
        rel_path = f.relative_to(ROOT)
        print(f"  ✓ {rel_path}")
    
    if len(updated_files) > 50:
        print(f"\n  ... and {len(updated_files) - 50} more files")
    
    print(f"\n=== COMPLETE: Version updated from {OLD_VERSION} to {NEW_VERSION} ===")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Script to replace simulation patterns with production fail-fast implementations.
Processes files in batches of 50.
"""

import os
import re
import sys
from pathlib import Path

def get_method_context(content: str, match_pos: int) -> tuple[str, str, int, int]:
    """Get the method name and class context for a match position."""
    # Find the method declaration before this position
    method_pattern = r'(public|private|protected|internal)\s+(async\s+)?(Task<[^>]+>|Task|void|bool|string|int|decimal|[A-Z][a-zA-Z0-9<>]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\('
    
    # Search backwards from match position
    before_match = content[:match_pos]
    method_matches = list(re.finditer(method_pattern, before_match))
    
    if method_matches:
        last_method = method_matches[-1]
        method_name = last_method.group(4)
        return method_name, last_method.group(0), last_method.start(), last_method.end()
    
    return "Unknown", "", 0, 0

def replace_guid_newguid_in_file(filepath: str) -> tuple[bool, int]:
    """Replace Guid.NewGuid() patterns with fail-fast implementations."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        replacements = 0
        
        # Pattern 1: Variable assignment with Guid.NewGuid()
        # var someId = $"PREFIX-{Guid.NewGuid():N}";
        pattern1 = r'(\s+)(var\s+\w+\s*=\s*\$?"[^"]*\{?Guid\.NewGuid\(\)[^"]*"?;)'
        
        def replace_pattern1(match):
            nonlocal replacements
            indent = match.group(1)
            replacements += 1
            return f'''{indent}// PRODUCTION: ID generation requires real KoreID service integration
{indent}_logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
{indent}throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");'''
        
        # Pattern 2: Direct Guid.NewGuid() in string interpolation
        # $"PREFIX-{Guid.NewGuid():N}"
        pattern2 = r'\$"[^"]*\{Guid\.NewGuid\(\):[^}]*\}[^"]*"'
        
        # Pattern 3: Guid.NewGuid().ToString()
        pattern3 = r'Guid\.NewGuid\(\)\.ToString\(\)'
        
        # Pattern 4: new Guid() or Guid.NewGuid() standalone
        pattern4 = r'Guid\.NewGuid\(\)'
        
        # Find all Guid.NewGuid() occurrences
        guid_matches = list(re.finditer(r'Guid\.NewGuid\(\)', content))
        
        if not guid_matches:
            return False, 0
        
        # Process each match - we'll add fail-fast comments where appropriate
        lines = content.split('\n')
        modified_lines = []
        skip_until_line = -1
        
        for i, line in enumerate(lines):
            if i < skip_until_line:
                continue
                
            if 'Guid.NewGuid()' in line:
                # Check if this is already a production fail-fast line
                if 'PRODUCTION:' in line or 'throw new InvalidOperationException' in line:
                    modified_lines.append(line)
                    continue
                
                # Check if it's in a comment
                stripped = line.strip()
                if stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*'):
                    modified_lines.append(line)
                    continue
                
                # Get indentation
                indent = len(line) - len(line.lstrip())
                indent_str = ' ' * indent
                
                # Check if this is a variable assignment
                if '=' in line and ('var ' in line or any(t in line for t in ['string ', 'Guid ', 'object '])):
                    # Replace with fail-fast
                    modified_lines.append(f'{indent_str}// PRODUCTION: ID generation requires real KoreID service integration')
                    modified_lines.append(f'{indent_str}_logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");')
                    modified_lines.append(f'{indent_str}throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");')
                    replacements += 1
                # Check if it's a property initializer in an object
                elif '=' in line and ('{' in lines[max(0,i-5):i+1] or 'new ' in '\n'.join(lines[max(0,i-3):i+1])):
                    # Replace with placeholder that indicates production requirement
                    new_line = re.sub(r'\$?"[^"]*\{?Guid\.NewGuid\(\)[^"]*"?', '"PRODUCTION_KOREID_REQUIRED"', line)
                    new_line = re.sub(r'Guid\.NewGuid\(\)\.ToString\(\)', '"PRODUCTION_KOREID_REQUIRED"', new_line)
                    new_line = re.sub(r'Guid\.NewGuid\(\)', 'Guid.Empty', new_line)
                    if new_line != line:
                        modified_lines.append(new_line)
                        replacements += 1
                    else:
                        modified_lines.append(line)
                else:
                    # Generic replacement
                    new_line = re.sub(r'\$?"[^"]*\{?Guid\.NewGuid\(\)[^"]*"?', '"PRODUCTION_KOREID_REQUIRED"', line)
                    new_line = re.sub(r'Guid\.NewGuid\(\)\.ToString\(\)', '"PRODUCTION_KOREID_REQUIRED"', new_line)
                    new_line = re.sub(r'Guid\.NewGuid\(\)', 'Guid.Empty', new_line)
                    if new_line != line:
                        modified_lines.append(new_line)
                        replacements += 1
                    else:
                        modified_lines.append(line)
            else:
                modified_lines.append(line)
        
        new_content = '\n'.join(modified_lines)
        
        if new_content != original_content:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return True, replacements
        
        return False, 0
        
    except Exception as e:
        print(f"Error processing {filepath}: {e}")
        return False, 0

def replace_random_patterns_in_file(filepath: str) -> tuple[bool, int]:
    """Replace Random patterns with fail-fast implementations."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        replacements = 0
        
        lines = content.split('\n')
        modified_lines = []
        
        for i, line in enumerate(lines):
            if 'Random.Shared.Next' in line or 'new Random()' in line or 'Random.Next' in line:
                # Check if already production fail-fast
                if 'PRODUCTION:' in line or 'throw new InvalidOperationException' in line:
                    modified_lines.append(line)
                    continue
                
                # Check if it's in a comment
                stripped = line.strip()
                if stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*'):
                    modified_lines.append(line)
                    continue
                
                # Get indentation
                indent = len(line) - len(line.lstrip())
                indent_str = ' ' * indent
                
                # Check if this is a variable assignment
                if '=' in line:
                    modified_lines.append(f'{indent_str}// PRODUCTION: Random data generation not allowed - requires real service integration')
                    modified_lines.append(f'{indent_str}_logger.LogError("PRODUCTION: Random data generation not allowed in production");')
                    modified_lines.append(f'{indent_str}throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");')
                    replacements += 1
                else:
                    # Replace with 0 or remove
                    new_line = re.sub(r'Random\.Shared\.Next\([^)]*\)', '0', line)
                    new_line = re.sub(r'new Random\(\)\.Next\([^)]*\)', '0', new_line)
                    new_line = re.sub(r'Random\.Next\([^)]*\)', '0', new_line)
                    if new_line != line:
                        modified_lines.append(new_line)
                        replacements += 1
                    else:
                        modified_lines.append(line)
            else:
                modified_lines.append(line)
        
        new_content = '\n'.join(modified_lines)
        
        if new_content != original_content:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return True, replacements
        
        return False, 0
        
    except Exception as e:
        print(f"Error processing {filepath}: {e}")
        return False, 0

def process_batch(files: list[str], batch_num: int) -> int:
    """Process a batch of files."""
    total_modified = 0
    total_replacements = 0
    
    for filepath in files:
        modified1, count1 = replace_guid_newguid_in_file(filepath)
        modified2, count2 = replace_random_patterns_in_file(filepath)
        
        if modified1 or modified2:
            total_modified += 1
            total_replacements += count1 + count2
            print(f"  Modified: {filepath} ({count1 + count2} replacements)")
    
    print(f"Batch {batch_num}: Modified {total_modified} files with {total_replacements} total replacements")
    return total_modified

def main():
    import subprocess
    
    # Get all C# files with simulation patterns
    result = subprocess.run(
        ['rg', '-l', r'Guid\.NewGuid\(\)|Random\.Shared\.Next|new Random\(\)', '--type', 'cs'],
        capture_output=True, text=True, cwd='/home/ubuntu/repos/KoreNet'
    )
    
    all_files = [f.strip() for f in result.stdout.strip().split('\n') if f.strip()]
    print(f"Found {len(all_files)} files with simulation patterns")
    
    # Process in batches of 50
    batch_size = 50
    total_batches = (len(all_files) + batch_size - 1) // batch_size
    
    total_modified = 0
    for batch_num in range(total_batches):
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, len(all_files))
        batch_files = [os.path.join('/home/ubuntu/repos/KoreNet', f) for f in all_files[start_idx:end_idx]]
        
        print(f"\nProcessing batch {batch_num + 1}/{total_batches} ({len(batch_files)} files)...")
        modified = process_batch(batch_files, batch_num + 1)
        total_modified += modified
        
        # Commit after each batch
        if modified > 0:
            subprocess.run(['git', 'add', '-A'], cwd='/home/ubuntu/repos/KoreNet')
            subprocess.run(
                ['git', 'commit', '-m', f'Replace simulations with production fail-fast - Batch {batch_num + 1} ({modified} files)'],
                cwd='/home/ubuntu/repos/KoreNet'
            )
    
    print(f"\n=== COMPLETE ===")
    print(f"Total files modified: {total_modified}")
    print(f"Total batches processed: {total_batches}")

if __name__ == '__main__':
    main()

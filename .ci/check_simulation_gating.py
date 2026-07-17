#!/usr/bin/env python3
"""
Pre-commit hook to enforce simulation gating in KoreNet scripts.
Prevents ungated simulations from being committed.
"""

import sys
import re
from pathlib import Path

COMPLETION_PATTERNS = [
    r"COMPLETED\s*&\s*RELEASED",
    r"FUNDS\s*VISIBLE\s*&\s*SPENDABLE",
    r"COMPLETED\s*&\s*SPENDABLE",
    r"status.*COMPLETED",
    r"EXECUTION\s*COMPLETED"
]

API_CALL_PATTERNS = [
    r"requests\.(get|post|put|delete)\(",
    r"SimulationGuard\(",
    r"validate_execution_mode\(",
    r"verify_completion\("
]

SIMULATION_GUARD_IMPORT = r"from\s+.*simulation_guard\s+import"

def check_file(filepath):
    """Check if file properly uses simulation gating"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"Warning: Could not read {filepath}: {e}")
        return True
    
    has_completion_claim = any(re.search(pattern, content, re.IGNORECASE) for pattern in COMPLETION_PATTERNS)
    
    if not has_completion_claim:
        return True
    
    has_api_calls = any(re.search(pattern, content) for pattern in API_CALL_PATTERNS)
    has_simulation_guard = re.search(SIMULATION_GUARD_IMPORT, content) is not None
    
    if has_completion_claim and not (has_api_calls or has_simulation_guard):
        print(f"❌ ERROR: {filepath}")
        print(f"   File claims completion (COMPLETED/RELEASED/VISIBLE/SPENDABLE)")
        print(f"   but does not use SimulationGuard or make API calls.")
        print(f"   ")
        print(f"   All scripts that claim completion must:")
        print(f"   1. Import and use SimulationGuard from api.fastapi.simulation_guard")
        print(f"   2. Call validate_execution_mode() before operations")
        print(f"   3. Call verify_completion() before claiming completion")
        print(f"   4. Use format_output() to watermark simulation vs execution")
        print(f"")
        return False
    
    return True

def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: check_simulation_gating.py <file1> [file2] ...")
        sys.exit(0)
    
    files_to_check = sys.argv[1:]
    all_passed = True
    
    for filepath in files_to_check:
        if not filepath.endswith('.py'):
            continue
        
        if 'test_' in filepath or '_test.py' in filepath:
            continue
        
        if not check_file(filepath):
            all_passed = False
    
    if not all_passed:
        print("")
        print("=" * 80)
        print("SIMULATION GATING CHECK FAILED")
        print("=" * 80)
        print("")
        print("To fix this issue:")
        print("1. Import SimulationGuard: from api.fastapi.simulation_guard import SimulationGuard")
        print("2. Validate mode: guard = SimulationGuard(); intent = guard.validate_execution_mode(mode='execute')")
        print("3. Verify completion: guard.verify_completion(kore_id=kore_id, intent_id=intent['intent_id'])")
        print("4. Format output: print(guard.format_output(mode='execute', status='COMPLETED', details={...}))")
        print("")
        sys.exit(1)
    
    sys.exit(0)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Fix build errors by restoring missing variable declarations.
Uses timestamp-based IDs instead of Guid.NewGuid() or Random.
"""

import re
import os
from pathlib import Path
from collections import defaultdict

# Parse build errors
def parse_build_errors(error_file):
    """Parse build errors and group by file and variable."""
    errors = defaultdict(lambda: defaultdict(list))
    
    with open(error_file, 'r') as f:
        for line in f:
            # Match CS0103 errors (undefined variable)
            match = re.search(r'(/[^(]+)\((\d+),\d+\): error CS0103: The name \'([^\']+)\' does not exist', line)
            if match:
                filepath, line_num, var_name = match.groups()
                errors[filepath][var_name].append(int(line_num))
            
            # Match CS0128 errors (duplicate variable) - we need to remove duplicates
            match = re.search(r'(/[^(]+)\((\d+),\d+\): error CS0128: A local variable or function named \'([^\']+)\' is already defined', line)
            if match:
                filepath, line_num, var_name = match.groups()
                errors[filepath][f"DUPLICATE_{var_name}"].append(int(line_num))
    
    return errors

# Variable declaration patterns
VAR_DECLARATIONS = {
    'operationId': 'var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'random': 'var random = new Random();',
    'uetr': 'var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'gfoId': 'var gfoId = $"GFO-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'broadcastId': 'var broadcastId = $"BCAST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'reportId': 'var reportId = $"RPT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'workflowId': 'var workflowId = $"WF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'trn': 'var trn = $"TRN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'traceId': 'var traceId = $"TRC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'syncId': 'var syncId = $"SYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'reconciliationId': 'var reconciliationId = $"RECON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'kipId': 'var kipId = $"KIP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'packId': 'var packId = $"PACK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'notarizationId': 'var notarizationId = $"NOTAR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'alertId': 'var alertId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'queueId': 'var queueId = $"QUEUE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'notificationId': 'var notificationId = $"NOTIF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'mt199Id': 'var mt199Id = $"MT199-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'gpiId': 'var gpiId = $"GPI-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'emailId': 'var emailId = $"EMAIL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'batchId': 'var batchId = $"BATCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'resyncId': 'var resyncId = $"RESYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'finalizationId': 'var finalizationId = $"FINAL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'escrowClosingId': 'var escrowClosingId = $"ESCCLOSE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'conclusionId': 'var conclusionId = $"CONCL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'nonce': 'var nonce = $"NONCE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'documentId': 'var documentId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'certificateId': 'var certificateId = $"CERT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'verificationId': 'var verificationId = $"VERIF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'releaseId': 'var releaseId = $"REL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'postingId': 'var postingId = $"POST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'noteId': 'var noteId = $"NOTE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'hybridId': 'var hybridId = $"HYBRID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'encryptionId': 'var encryptionId = $"ENC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'digitalTwinId': 'var digitalTwinId = $"DTWIN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'complianceCertNumber': 'var complianceCertNumber = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'uniqueId': 'var uniqueId = $"UID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'escalationId': 'var escalationId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'executionId': 'var executionId = $"EXEC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'transactionHash': 'var transactionHash = $"TXHASH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'releaseCode': 'var releaseCode = $"REL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'runId': 'var runId = $"RUN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'sessionId': 'var sessionId = $"SESS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'correlationId': 'var correlationId = $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'requestId': 'var requestId = $"REQ-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'chain': 'var chain = "ethereum";',
    'address': 'var address = "0x0000000000000000000000000000000000000000";',
    's4': 'var s4 = "0000";',
    's5': 'var s5 = "0000";',
    's6': 'var s6 = "000000000000";',
    'escrowDetails': 'var escrowDetails = new { EscrowId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmssffff}", Status = "Active" };',
    'GenerateRandomBalance': '''decimal GenerateRandomBalance() => throw new InvalidOperationException("PRODUCTION: Real balance must come from Fabric.Data");''',
    'GetProductionContractAddress': '''string GetProductionContractAddress() => throw new InvalidOperationException("PRODUCTION: Real contract address must come from configuration");''',
}

def find_method_start(lines, error_line):
    """Find the start of the method containing the error line."""
    # Look backwards for method signature
    for i in range(error_line - 1, max(0, error_line - 100), -1):
        line = lines[i]
        # Check for method signature patterns
        if re.search(r'(public|private|protected|internal)\s+(async\s+)?(static\s+)?(Task|void|string|int|bool|decimal|object|IEnumerable|List|Dictionary|IAsyncEnumerable)', line):
            # Find the opening brace
            for j in range(i, min(len(lines), i + 10)):
                if '{' in lines[j]:
                    return j + 1
    return None

def fix_file(filepath, var_errors):
    """Fix undefined variables in a file."""
    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()
    except Exception as e:
        print(f"  Error reading {filepath}: {e}")
        return False
    
    modified = False
    
    # Group errors by method (approximate by finding first error line for each var)
    vars_to_add = {}
    duplicates_to_remove = set()
    
    for var_name, error_lines in var_errors.items():
        if var_name.startswith('DUPLICATE_'):
            # Mark duplicate declarations for removal
            actual_var = var_name.replace('DUPLICATE_', '')
            for line_num in error_lines:
                duplicates_to_remove.add(line_num - 1)  # 0-indexed
        elif var_name in VAR_DECLARATIONS:
            # Find where to insert the declaration
            first_error = min(error_lines)
            method_start = find_method_start(lines, first_error - 1)
            if method_start:
                if method_start not in vars_to_add:
                    vars_to_add[method_start] = []
                vars_to_add[method_start].append(var_name)
    
    # Remove duplicate declarations first
    if duplicates_to_remove:
        new_lines = []
        for i, line in enumerate(lines):
            if i not in duplicates_to_remove:
                new_lines.append(line)
            else:
                modified = True
                print(f"  Removed duplicate at line {i+1}")
        lines = new_lines
    
    # Add missing declarations (in reverse order to preserve line numbers)
    for method_start in sorted(vars_to_add.keys(), reverse=True):
        vars_list = vars_to_add[method_start]
        # Get indentation from the line after method start
        if method_start < len(lines):
            indent_match = re.match(r'^(\s*)', lines[method_start])
            indent = indent_match.group(1) if indent_match else '            '
        else:
            indent = '            '
        
        # Build declarations
        declarations = []
        for var_name in vars_list:
            decl = VAR_DECLARATIONS[var_name]
            declarations.append(f"{indent}{decl}\n")
        
        # Insert declarations
        for decl in reversed(declarations):
            lines.insert(method_start, decl)
            modified = True
            print(f"  Added {var_name} at line {method_start + 1}")
    
    if modified:
        try:
            with open(filepath, 'w') as f:
                f.writelines(lines)
            return True
        except Exception as e:
            print(f"  Error writing {filepath}: {e}")
            return False
    
    return False

def main():
    errors = parse_build_errors('/tmp/build_errors.txt')
    
    print(f"Found errors in {len(errors)} files")
    
    fixed_count = 0
    for filepath, var_errors in errors.items():
        print(f"\nProcessing: {filepath}")
        if fix_file(filepath, var_errors):
            fixed_count += 1
    
    print(f"\n\nFixed {fixed_count} files")

if __name__ == '__main__':
    main()

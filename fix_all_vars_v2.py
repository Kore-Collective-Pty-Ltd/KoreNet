#!/usr/bin/env python3
"""
Comprehensive fix script v2 for all undefined variable errors in KoreNet.
Adds variable declarations at the beginning of methods that reference undefined variables.
Uses a more robust method detection approach.
"""

import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Variable name to declaration pattern mapping
VAR_DECLARATIONS = {
    'operationId': 'var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'random': 'var random = new Random();',
    'uetr': 'var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'broadcastId': 'var broadcastId = $"BCAST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'gfoId': 'var gfoId = $"GFO-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'reportId': 'var reportId = $"RPT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'traceId': 'var traceId = $"TRC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'workflowId': 'var workflowId = $"WF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'executionId': 'var executionId = $"EXEC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'ullReference': 'var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'trn': 'var trn = $"TRN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'skrId': 'var skrId = $"SKR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'syncId': 'var syncId = $"SYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'reconciliationId': 'var reconciliationId = $"RECON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'packId': 'var packId = $"PACK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'kipId': 'var kipId = $"KIP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'notarizationId': 'var notarizationId = $"NOTAR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'liquidationId': 'var liquidationId = $"LIQ-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'collateralId': 'var collateralId = $"COLL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'alertId': 'var alertId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'queueId': 'var queueId = $"QUEUE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'notificationId': 'var notificationId = $"NOTIF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'mt199Id': 'var mt199Id = $"MT199-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'gpiId': 'var gpiId = $"GPI-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'emailId': 'var emailId = $"EMAIL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'batchId': 'var batchId = $"BATCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'resyncId': 'var resyncId = $"RESYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'releaseCode': 'var releaseCode = $"REL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'msgId': 'var msgId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'runId': 'var runId = $"RUN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'closingId': 'var closingId = $"CLOSE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'certId': 'var certId = $"CERT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'triggerId': 'var triggerId = $"TRIG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'evidenceId': 'var evidenceId = $"EVID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'messageId': 'var messageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'transactionId': 'var transactionId = $"TXN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'sessionId': 'var sessionId = $"SESS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'requestId': 'var requestId = $"REQ-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'responseId': 'var responseId = $"RESP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'documentId': 'var documentId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'vaultId': 'var vaultId = $"VAULT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'escrowId': 'var escrowId = $"ESCROW-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'settlementId': 'var settlementId = $"SETTLE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'paymentId': 'var paymentId = $"PAY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'instructionId': 'var instructionId = $"INSTR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'anchorId': 'var anchorId = $"ANCHOR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'proofId': 'var proofId = $"PROOF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'tokenId': 'var tokenId = $"TOKEN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'jobId': 'var jobId = $"JOB-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'taskId': 'var taskId = $"TASK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'auditId': 'var auditId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'logId': 'var logId = $"LOG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'eventId': 'var eventId = $"EVENT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'correlationId': 'var correlationId = $"CORR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'referenceId': 'var referenceId = $"REF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'koreId': 'var koreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'ssiId': 'var ssiId = $"SSI-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'globalClosingId': 'var globalClosingId = $"GCLOSE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'nonce': 'var nonce = $"NONCE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'lockValue': 'var lockValue = $"LOCK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'lockHolder': 'var lockHolder = $"HOLDER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'transactionHash': 'var transactionHash = $"TXHASH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'verificationId': 'var verificationId = $"VERIFY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'releaseId': 'var releaseId = $"RELEASE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'postingId': 'var postingId = $"POST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'keyId': 'var keyId = $"KEY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'finalizationId': 'var finalizationId = $"FINAL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'escrowClosingId': 'var escrowClosingId = $"ESCCLOSE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'distributionId': 'var distributionId = $"DIST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'conclusionId': 'var conclusionId = $"CONCL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'directiveId': 'var directiveId = $"DIR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'certificateId': 'var certificateId = $"CERTID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'secondaryPidCode': 'var secondaryPidCode = $"SPID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'primaryPidCode': 'var primaryPidCode = $"PPID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'noteId': 'var noteId = $"NOTE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'kemId': 'var kemId = $"KEM-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
}


def get_build_errors():
    """Run dotnet build and capture CS0103 errors."""
    result = subprocess.run(
        ['dotnet', 'build', 'KoreNet.API/KoreNet.API.csproj', '--no-restore'],
        capture_output=True,
        text=True,
        cwd='/home/ubuntu/repos/KoreNet'
    )
    
    errors = defaultdict(lambda: defaultdict(set))
    
    for line in result.stderr.split('\n') + result.stdout.split('\n'):
        if 'error CS0103' in line:
            # Extract file path, line number, and variable name
            full_path_match = re.search(r'(/[^\s]+\.cs)\((\d+),\d+\).*error CS0103.*\'(\w+)\'', line)
            if full_path_match:
                full_path = full_path_match.group(1)
                line_num = int(full_path_match.group(2))
                var_name = full_path_match.group(3)
                errors[full_path][var_name].add(line_num)
    
    return errors


def find_method_containing_line(lines, target_line):
    """Find the method that contains the target line and return its opening brace line."""
    brace_count = 0
    in_method = False
    method_start = None
    
    for i in range(target_line - 1, -1, -1):
        line = lines[i].strip()
        
        # Count braces going backwards
        brace_count += line.count('}') - line.count('{')
        
        # If we've found a method signature
        if re.search(r'(public|private|protected|internal)\s+(async\s+)?(static\s+)?(override\s+)?(virtual\s+)?[\w<>\[\],\s\?]+\s+\w+\s*\([^)]*\)\s*$', line) or \
           re.search(r'(public|private|protected|internal)\s+(async\s+)?(static\s+)?(override\s+)?(virtual\s+)?[\w<>\[\],\s\?]+\s+\w+\s*\([^)]*\)\s*\{', line):
            # Find the opening brace
            for j in range(i, min(len(lines), i + 15)):
                if '{' in lines[j]:
                    return j + 1  # Return line after opening brace (1-indexed)
            return i + 1
    
    return None


def fix_file(file_path, var_errors):
    """Fix undefined variable errors in a single file."""
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        
        lines = content.split('\n')
        
        # Group errors by method start line
        method_vars = defaultdict(set)
        for var_name, line_nums in var_errors.items():
            if var_name not in VAR_DECLARATIONS:
                continue
            for line_num in line_nums:
                method_start = find_method_containing_line(lines, line_num)
                if method_start and method_start < len(lines):
                    method_vars[method_start].add(var_name)
        
        if not method_vars:
            return file_path, 0
        
        # Sort method starts in reverse order to avoid line number shifts
        sorted_methods = sorted(method_vars.keys(), reverse=True)
        
        fixes_made = 0
        for method_start in sorted_methods:
            vars_to_add = method_vars[method_start]
            
            # Get the indentation from the next non-empty line
            indent = '            '  # Default 12 spaces
            for i in range(method_start, min(len(lines), method_start + 5)):
                if lines[i].strip():
                    match = re.match(r'^(\s*)', lines[i])
                    if match:
                        indent = match.group(1)
                    break
            
            declarations = []
            for var_name in sorted(vars_to_add):
                if var_name in VAR_DECLARATIONS:
                    declarations.append(indent + VAR_DECLARATIONS[var_name])
            
            if declarations:
                # Insert declarations at method start
                insert_text = '\n'.join(declarations)
                lines.insert(method_start, insert_text)
                fixes_made += len(vars_to_add)
        
        if fixes_made > 0:
            with open(file_path, 'w') as f:
                f.write('\n'.join(lines))
            return file_path, fixes_made
        
        return file_path, 0
        
    except Exception as e:
        return file_path, f"Error: {e}"


def main():
    print("Getting build errors...")
    errors = get_build_errors()
    
    print(f"Found errors in {len(errors)} files")
    for path, var_errors in sorted(errors.items(), key=lambda x: -sum(len(v) for v in x[1].values()))[:10]:
        total = sum(len(v) for v in var_errors.values())
        print(f"  {path}: {total} errors")
    
    # Fix files in parallel
    fixed_count = 0
    total_fixes = 0
    error_count = 0
    
    with ThreadPoolExecutor(max_workers=30) as executor:
        futures = {executor.submit(fix_file, file_path, var_errors): file_path 
                   for file_path, var_errors in errors.items()}
        
        for future in as_completed(futures):
            file_path = futures[future]
            try:
                result_path, result = future.result()
                if isinstance(result, int) and result > 0:
                    print(f"Fixed {result} variables in {Path(result_path).name}")
                    fixed_count += 1
                    total_fixes += result
                elif isinstance(result, str):
                    print(f"Error in {Path(file_path).name}: {result}")
                    error_count += 1
            except Exception as e:
                print(f"Exception for {Path(file_path).name}: {e}")
                error_count += 1
    
    print(f"\nFixed {total_fixes} variables in {fixed_count} files, {error_count} errors")
    
    # Run build again to check
    print("\nRunning build to check remaining errors...")
    result = subprocess.run(
        ['dotnet', 'build', 'KoreNet.API/KoreNet.API.csproj', '--no-restore'],
        capture_output=True,
        text=True,
        cwd='/home/ubuntu/repos/KoreNet'
    )
    
    error_lines = [l for l in (result.stderr + result.stdout).split('\n') if 'error CS' in l]
    print(f"Remaining errors: {len(error_lines)}")


if __name__ == '__main__':
    main()

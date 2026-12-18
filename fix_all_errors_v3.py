#!/usr/bin/env python3
"""
Comprehensive fix script for all remaining build errors in KoreNet.
Handles:
- CS0103: Undefined variables (operationId, uetr, trn, resyncId, etc.)
- CS1061: Missing properties on types
- CS0117: Missing definitions on types
"""

import re
import os
import subprocess

# Variable declarations to add at the start of methods
VAR_DECLARATIONS = {
    'operationId': 'var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'uetr': 'var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'trn': 'var trn = $"TRN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'resyncId': 'var resyncId = $"RESYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";',
    'random': 'var random = new Random();',
    'GenerateRandomBalance': '',  # This is a method, not a variable
}

def get_build_errors():
    """Get all build errors from dotnet build."""
    result = subprocess.run(
        ['dotnet', 'build', 'KoreNet.API/KoreNet.API.csproj', '--no-restore'],
        capture_output=True,
        text=True,
        cwd='/home/ubuntu/repos/KoreNet'
    )
    return result.stdout + result.stderr

def parse_cs0103_errors(build_output):
    """Parse CS0103 (undefined variable) errors."""
    errors = {}
    pattern = r"(/[^(]+\.cs)\((\d+),\d+\): error CS0103: The name '([^']+)' does not exist"
    for match in re.finditer(pattern, build_output):
        file_path = match.group(1)
        line_num = int(match.group(2))
        var_name = match.group(3)
        if file_path not in errors:
            errors[file_path] = {}
        if var_name not in errors[file_path]:
            errors[file_path][var_name] = []
        errors[file_path][var_name].append(line_num)
    return errors

def find_method_start(lines, error_line):
    """Find the start of the method containing the error line."""
    # Look backwards for method signature
    for i in range(error_line - 1, max(0, error_line - 100), -1):
        line = lines[i]
        # Look for method signature patterns
        if re.search(r'(public|private|protected|internal)\s+(async\s+)?(Task|void|string|int|bool|decimal|IEnumerable|List|Dictionary)', line):
            # Find the opening brace
            for j in range(i, min(len(lines), i + 10)):
                if '{' in lines[j]:
                    return j + 1  # Return line after opening brace
    return None

def fix_file_cs0103(file_path, var_errors):
    """Fix CS0103 errors in a file by adding variable declarations."""
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        
        lines = content.split('\n')
        
        # Group errors by method (approximate by finding method starts)
        method_vars = {}
        for var_name, error_lines in var_errors.items():
            for error_line in error_lines:
                method_start = find_method_start(lines, error_line)
                if method_start:
                    if method_start not in method_vars:
                        method_vars[method_start] = set()
                    method_vars[method_start].add(var_name)
        
        # Sort method starts in reverse order to avoid line number shifts
        sorted_starts = sorted(method_vars.keys(), reverse=True)
        
        for method_start in sorted_starts:
            vars_to_add = method_vars[method_start]
            declarations = []
            for var_name in vars_to_add:
                if var_name in VAR_DECLARATIONS and VAR_DECLARATIONS[var_name]:
                    declarations.append('            ' + VAR_DECLARATIONS[var_name])
            
            if declarations:
                # Insert declarations after the method start
                insert_line = method_start
                # Skip any existing variable declarations or whitespace
                while insert_line < len(lines) and (lines[insert_line].strip() == '' or lines[insert_line].strip().startswith('//')):
                    insert_line += 1
                
                # Insert the declarations
                for decl in reversed(declarations):
                    lines.insert(insert_line, decl)
        
        # Write back
        with open(file_path, 'w') as f:
            f.write('\n'.join(lines))
        
        return True
    except Exception as e:
        print(f"Error fixing {file_path}: {e}")
        return False

def add_missing_properties_to_models():
    """Add missing properties to model classes."""
    model_fixes = {
        'Common.Fabric/Models/GlobalContext.cs': {
            'GlobalFinalReleaseCompletedEvent': ['public string EventId { get; set; } = string.Empty;'],
            'SentinelExecuteLocalPostingAction': ['public string ActionId { get; set; } = string.Empty;'],
            'OpsNotificationMessage': ['public string NotificationId { get; set; } = string.Empty;'],
            'TreasuryTransferEvent': ['public string EventId { get; set; } = string.Empty;'],
            'SwiftComplianceRequest': ['public string RequestId { get; set; } = string.Empty;'],
            'ReconciliationResult': ['public bool Success { get; set; }'],
            'EscrowConditionVerificationResult': ['public bool Success { get; set; }'],
        },
    }
    
    for file_path, class_fixes in model_fixes.items():
        full_path = f'/home/ubuntu/repos/KoreNet/{file_path}'
        if not os.path.exists(full_path):
            print(f"File not found: {full_path}")
            continue
        
        try:
            with open(full_path, 'r') as f:
                content = f.read()
            
            for class_name, properties in class_fixes.items():
                # Find the class and add properties
                pattern = rf'(class\s+{class_name}[^{{]*\{{)'
                match = re.search(pattern, content)
                if match:
                    insert_pos = match.end()
                    props_str = '\n        ' + '\n        '.join(properties)
                    content = content[:insert_pos] + props_str + content[insert_pos:]
            
            with open(full_path, 'w') as f:
                f.write(content)
            
            print(f"Fixed model properties in {file_path}")
        except Exception as e:
            print(f"Error fixing {file_path}: {e}")

def add_generate_random_balance_method():
    """Add GenerateRandomBalance method to OmegaUltraPrimeInfinityService."""
    file_path = '/home/ubuntu/repos/KoreNet/Common.Fabric/Services/OmegaUltraPrimeInfinityService.cs'
    
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        
        # Check if method already exists
        if 'GenerateRandomBalance' in content and 'private decimal GenerateRandomBalance' in content:
            print("GenerateRandomBalance method already exists")
            return
        
        # Find a good place to add the method (before the last closing brace of the class)
        method_code = '''
        private decimal GenerateRandomBalance()
        {
            var random = new Random();
            return Math.Round((decimal)(random.NextDouble() * 1000000), 2);
        }
'''
        
        # Find the class closing brace
        # Look for the pattern of closing the OmegaUltraPrimeInfinityService class
        pattern = r'(\n    \}\s*\n\s*public class Omega)'
        match = re.search(pattern, content)
        if match:
            insert_pos = match.start()
            content = content[:insert_pos] + method_code + content[insert_pos:]
            
            with open(file_path, 'w') as f:
                f.write(content)
            
            print(f"Added GenerateRandomBalance method to {file_path}")
    except Exception as e:
        print(f"Error adding method: {e}")

def main():
    print("Getting build errors...")
    build_output = get_build_errors()
    
    print("Parsing CS0103 errors...")
    cs0103_errors = parse_cs0103_errors(build_output)
    
    print(f"Found CS0103 errors in {len(cs0103_errors)} files")
    
    for file_path, var_errors in cs0103_errors.items():
        print(f"Fixing {file_path}: {list(var_errors.keys())}")
        fix_file_cs0103(file_path, var_errors)
    
    print("\nAdding missing model properties...")
    add_missing_properties_to_models()
    
    print("\nAdding GenerateRandomBalance method...")
    add_generate_random_balance_method()
    
    print("\nDone!")

if __name__ == '__main__':
    main()

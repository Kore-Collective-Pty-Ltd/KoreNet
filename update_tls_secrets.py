#!/usr/bin/env python3
"""
Update all TLS secrets in Helm chart values.yaml files to use korenetcloud
"""
import os
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

def update_tls_secret_in_file(values_file):
    """Update TLS secret names in a values.yaml file"""
    try:
        with open(values_file, 'r') as f:
            content = f.read()
        
        original_content = content
        
        if 'secretName: korenetcloud' in content or 'secretName: korenetvip' in content:
            return f"✓ {values_file} - already using korenetcloud/korenetvip"
        
        if 'secretName: postgres-credentials' in content or \
           'secretName: redis-credentials' in content or \
           'secretName: ci-webhook-credentials' in content or \
           'secretName: stripehook-secret' in content:
            return f"⊘ {values_file} - skipped (non-TLS secrets)"
        
        tls_secret_patterns = [
            r'secretName: korenet-api-tls',
            r'secretName: wildcardcloudcert',
            r'secretName: monitoring-tls',
            r'secretName: azureaifoundry-tls',
            r'secretName: integrations-tls',
            r'secretName: smartcontracts-tls',
            r'secretName: extensions-tls',
            r'secretName: reconciliation-tls',
            r'secretName: \w+-tls(?!\s*#)',  # Generic pattern for any *-tls
        ]
        
        for pattern in tls_secret_patterns:
            content = re.sub(pattern, 'secretName: korenetcloud', content)
        
        if content != original_content:
            with open(values_file, 'w') as f:
                f.write(content)
            return f"✓ {values_file} - updated to korenetcloud"
        else:
            return f"⊘ {values_file} - no changes needed"
            
    except Exception as e:
        return f"✗ {values_file} - error: {str(e)}"

def main():
    """Main function to update all TLS secrets"""
    charts_dir = Path('/home/ubuntu/repos/KoreNet/Infrastructure/helm/korenet-umbrella/charts')
    
    values_files = list(charts_dir.rglob('values.yaml'))
    
    print(f"Found {len(values_files)} values.yaml files to process")
    print("=" * 80)
    
    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(update_tls_secret_in_file, f): f for f in values_files}
        
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(result)
    
    print("=" * 80)
    print(f"\nProcessed {len(results)} files")
    updated = len([r for r in results if r.startswith('✓') and 'updated' in r])
    already_correct = len([r for r in results if r.startswith('✓') and 'already' in r])
    skipped = len([r for r in results if r.startswith('⊘')])
    errors = len([r for r in results if r.startswith('✗')])
    
    print(f"Updated: {updated}")
    print(f"Already correct: {already_correct}")
    print(f"Skipped: {skipped}")
    print(f"Errors: {errors}")

if __name__ == '__main__':
    main()

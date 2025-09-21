#!/usr/bin/env python3
"""
Fix Deployment Image Names
Update failing deployments to use correct ACR image names
"""

import subprocess
import json

def fix_deployment_image(deployment_name, correct_image):
    """Fix a single deployment's image name"""
    try:
        patch_data = {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": deployment_name,
                                "image": correct_image
                            }
                        ]
                    }
                }
            }
        }
        
        cmd = f"kubectl patch deployment {deployment_name} -n korenet -p '{json.dumps(patch_data)}'"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode == 0:
            return f"✅ {deployment_name}: Updated to {correct_image}"
        else:
            return f"❌ {deployment_name}: Failed - {result.stderr[:200]}"
            
    except Exception as e:
        return f"❌ {deployment_name}: Exception - {str(e)[:200]}"

if __name__ == "__main__":
    print("🔧 Fixing Deployment Image Names")
    print("=" * 50)
    
    image_fixes = {
        'charts-module': 'korenetsacr.azurecr.io/charts:7.7.7',
        'docs-module': 'korenetsacr.azurecr.io/docs:7.7.7',
        'flashloan-module': 'korenetsacr.azurecr.io/flashloan:7.7.7',
        'flashmint-module': 'korenetsacr.azurecr.io/flashmint:7.7.7',
        'isdo-module': 'korenetsacr.azurecr.io/isdo:7.7.7',
        'keymanager-module': 'korenetsacr.azurecr.io/keymanager:7.7.7',
        'compliance-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7',
        'governance-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7',
        'koretunnel-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7',
        'security-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7',
        'smartcontract-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7',
        'unify-module': 'korenetsacr.azurecr.io/korenet/api:7.7.7'
    }
    
    results = []
    for deployment, image in image_fixes.items():
        result = fix_deployment_image(deployment, image)
        print(result)
        results.append(result)
    
    successful = len([r for r in results if r.startswith('✅')])
    failed = len([r for r in results if r.startswith('❌')])
    
    print(f"\n📊 Fix Summary:")
    print(f"   ✅ Fixed: {successful}")
    print(f"   ❌ Failed: {failed}")
    
    if successful > 0:
        print(f"\n🔄 Waiting for deployments to restart...")
        subprocess.run("sleep 30", shell=True)
        
        print(f"\n🔍 Checking pod status...")
        subprocess.run("kubectl get pods -n korenet | grep -E '(charts-module|docs-module|flashloan-module|flashmint-module|isdo-module|keymanager-module|compliance-module|governance-module|koretunnel-module|security-module|smartcontract-module|unify-module)'", shell=True)

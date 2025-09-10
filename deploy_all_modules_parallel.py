#!/usr/bin/env python3
"""
Deploy All KoreNet Modules in Parallel
Deploys all modules from modules.json using kubectl to bypass Helm ownership issues
"""

import subprocess
import json
import concurrent.futures
import yaml
import os
import time
from datetime import datetime

def fix_secret_ownership():
    """Fix secret ownership metadata issues"""
    print("🔧 Fixing secret ownership metadata...")
    
    secrets_to_fix = [
        'korevault-secrets',
        'korenet-secrets',
        'database-connection-string',
        'postgresql',
        'rabbitmq',
        'redis'
    ]
    
    for secret_name in secrets_to_fix:
        try:
            get_cmd = f"kubectl get secret {secret_name} -n korenet -o yaml"
            result = subprocess.run(get_cmd, shell=True, capture_output=True, text=True)
            
            if result.returncode != 0:
                continue
            
            secret_data = yaml.safe_load(result.stdout)
            
            if 'metadata' not in secret_data:
                secret_data['metadata'] = {}
            if 'labels' not in secret_data['metadata']:
                secret_data['metadata']['labels'] = {}
            if 'annotations' not in secret_data['metadata']:
                secret_data['metadata']['annotations'] = {}
            
            secret_data['metadata']['labels']['app.kubernetes.io/managed-by'] = 'Helm'
            secret_data['metadata']['annotations']['meta.helm.sh/release-name'] = 'korenet-umbrella'
            secret_data['metadata']['annotations']['meta.helm.sh/release-namespace'] = 'korenet'
            
            apply_cmd = f"echo '{yaml.dump(secret_data)}' | kubectl apply -f -"
            subprocess.run(apply_cmd, shell=True, check=True)
            
            print(f"   ✅ Fixed {secret_name}")
            
        except Exception as e:
            print(f"   ⚠️ Could not fix {secret_name}: {e}")

def deploy_module(module_info):
    """Deploy a single module using kubectl"""
    name = module_info['name']
    namespace = 'korenet'
    
    chart_name_mappings = {
        'Fabric.Common': 'common-fabric',
        'Fabric.Data': 'fabric-data', 
        'Fabric.Core': 'fabric-core',
        'KoreBridge': 'korebridge-module',
        'KoreLedger': 'koreledger-module',
        'KoreChainExplorer': 'korechainexplorer-module',
        'FlashLoans': 'flashloan-module',
        'FlashMint': 'flashmint-module',
        'KoreNow': 'korenow-module',
        'KoreRouter': 'korerouter-module',
        'KoreNation': 'korenation-module',
        'KorePulse': 'korepulse-module',
        'KoreValues': 'korevalues-module',
        'KoreVault': 'korevault-module',
        'KoreVaultDAO': 'korevaultdao-module',
        'KorePay': 'korepay-module',
        'PayLockX': 'paylockx-monitor',
        'PayBlockX': 'payblockx-module',
        'Sentinel': 'sentinel-module',
        'Monitoring': 'monitoring-module',
        'KoreDoctor': 'koredoctor-module',
        'KoreGuard': 'koreguard-module',
        'Benjii': 'benjii',
        'VIP': 'vip-module',
        'Treasury': 'treasury-module',
        'Admin': 'admin-module',
        'Card': 'card-module',
        'Morrison': 'morrison-module',
        'SaharaSands': 'saharasands-module',
        'RRR': 'rrr-module'
    }
    
    if name in chart_name_mappings:
        chart_name = chart_name_mappings[name]
    else:
        chart_name = name
    
    start_time = time.time()
    
    try:
        chart_path = f"./Infrastructure/helm/korenet-umbrella/charts/{chart_name}"
        if not os.path.exists(chart_path):
            return f"⚠️ {name}: Chart not found at {chart_path}"
        
        helm_cmd = f"helm template {chart_name} {chart_path} --namespace {namespace} --set image.tag=4.5.2"
        result = subprocess.run(helm_cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode != 0:
            return f"❌ {name}: Helm template failed - {result.stderr[:200]}"
        
        if not result.stdout.strip():
            return f"⚠️ {name}: No manifests generated"
        
        kubectl_cmd = f"echo '{result.stdout}' | kubectl apply -f -"
        apply_result = subprocess.run(kubectl_cmd, shell=True, capture_output=True, text=True)
        
        if apply_result.returncode != 0:
            return f"❌ {name}: kubectl apply failed - {apply_result.stderr[:200]}"
        
        elapsed = time.time() - start_time
        return f"✅ {name}: Deployed successfully ({elapsed:.1f}s)"
        
    except Exception as e:
        elapsed = time.time() - start_time
        return f"❌ {name}: Exception - {str(e)[:200]} ({elapsed:.1f}s)"

def deploy_infrastructure_first():
    """Deploy core infrastructure components first"""
    print("🏗️ Deploying core infrastructure components...")
    
    infrastructure_modules = [
        'postgresql',
        'redis', 
        'rabbitmq',
        'fabric-data',
        'korenet-api',
        'koreid-module',
        'korevalues-module',
        'korepulse-module'
    ]
    
    for module_name in infrastructure_modules:
        try:
            if module_name in ['postgresql', 'redis', 'rabbitmq']:
                if module_name == 'postgresql':
                    cmd = "helm upgrade --install postgresql bitnami/postgresql --version 12.1.9 -n korenet --create-namespace"
                elif module_name == 'redis':
                    cmd = "helm upgrade --install redis bitnami/redis --version 17.3.7 -n korenet"
                elif module_name == 'rabbitmq':
                    cmd = "helm upgrade --install rabbitmq bitnami/rabbitmq --version 11.1.3 -n korenet"
                
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"   ✅ {module_name}: Deployed")
                else:
                    print(f"   ⚠️ {module_name}: Already exists or failed")
            else:
                chart_path = f"./Infrastructure/helm/korenet-umbrella/charts/{module_name}"
                if os.path.exists(chart_path):
                    cmd = f"helm upgrade --install {module_name} {chart_path} -n korenet --set image.tag=4.5.2"
                    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                    if result.returncode == 0:
                        print(f"   ✅ {module_name}: Deployed")
                    else:
                        print(f"   ⚠️ {module_name}: Already exists or failed")
                        
        except Exception as e:
            print(f"   ❌ {module_name}: {e}")

if __name__ == "__main__":
    print("🚀 Deploying All KoreNet Modules in Parallel")
    print("=" * 70)
    
    fix_secret_ownership()
    
    deploy_infrastructure_first()
    
    try:
        with open('modules.json', 'r') as f:
            modules_data = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load modules.json: {e}")
        exit(1)
    
    infrastructure_modules = {'postgresql', 'redis', 'rabbitmq', 'fabric-data', 'korenet-api', 'koreid-module', 'korevalues-module', 'korepulse-module'}
    modules_to_deploy = [m for m in modules_data['korenet_modules'] 
                        if m['name'] not in infrastructure_modules]
    
    print(f"\n🎯 Deploying {len(modules_to_deploy)} remaining modules in parallel...")
    start_time = time.time()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(deploy_module, module) 
                  for module in modules_to_deploy]
        
        results = []
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            print(result)
            results.append(result)
    
    total_time = time.time() - start_time
    successful = len([r for r in results if r.startswith('✅')])
    failed = len([r for r in results if r.startswith('❌')])
    warnings = len([r for r in results if r.startswith('⚠️')])
    
    print(f"\n📊 Deployment Summary:")
    print(f"   ✅ Successful: {successful}")
    print(f"   ❌ Failed: {failed}")
    print(f"   ⚠️ Warnings: {warnings}")
    print(f"   ⏱️ Total time: {total_time:.1f}s")
    print(f"   🚀 Modules deployed: {successful}/{len(modules_to_deploy)}")
    
    if failed > 0:
        print(f"\n⚠️ {failed} deployments had issues. Check logs above for details.")
    else:
        print(f"\n✅ All {successful} modules deployed successfully!")
    
    print(f"\n🔍 Verifying deployment status...")
    subprocess.run("kubectl get pods -n korenet", shell=True)

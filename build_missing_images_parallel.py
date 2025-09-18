#!/usr/bin/env python3
"""
Build Missing Container Images in Parallel
Builds all missing KoreNet container images that are causing ImagePullBackOff errors
"""

import subprocess
import json
import concurrent.futures
import os
import time
from datetime import datetime

def authenticate_acr():
    """Authenticate with Azure Container Registry"""
    try:
        print("🔐 Authenticating with Azure Container Registry...")
        subprocess.run("az acr login --name korenetsacr", shell=True, check=True)
        return True
    except Exception as e:
        print(f"❌ ACR authentication failed: {e}")
        return False

def build_and_push_image(module_info):
    """Build and push a single container image"""
    name = module_info['name']
    dockerfile = module_info.get('dockerfile', f'charts/{name}/Dockerfile')
    image_name = f"korenetsacr.azurecr.io/korenet/{name}:4.5.2"
    
    start_time = time.time()
    
    try:
        if not os.path.exists(dockerfile):
            dockerfile_mappings = {
                'korenet-api': 'KoreNet.API/Dockerfile',
                'fabric-data': 'Fabric.Data/Dockerfile',
                'bitcoin-service': 'BitcoinService.Module/Dockerfile',
                'bitcoin-node': 'BitcoinService.Module/Dockerfile',
                'cryptohost-service': 'CryptoHostService.Module/Dockerfile',
                'koredoctor-module': 'KoreDoctor.Module/Dockerfile',
                'koreid-module': 'KoreID.Module/Dockerfile',
                'korebridge-module': 'KoreBridge.Module/Dockerfile',
                'koreoracle-module': 'KoreOracle.Module/Dockerfile',
                'korepulse-module': 'KorePulse.Module/Dockerfile',
                'korerouter-module': 'KoreRouter.Module/Dockerfile',
                'korevalues-module': 'KoreValues.Module/Dockerfile',
                'korevaultdao-module': 'KoreVaultDAO.Module/Dockerfile',
                'lick-module': 'LICK.Module/Dockerfile',
                'morrison-module': 'Morrison.Module/Dockerfile',
                'stablecoin-module': 'Stablecoin.Module/Dockerfile',
                'stripe-webhook': 'KoreNet.StripeWebhook/Dockerfile',
                'globalmesh-dashboard': 'GlobalMesh.Dashboard/Dockerfile',
                'koresettlement-module': 'KoreSettlement.Module/Dockerfile',
                'charts-module': 'KoreNet.API/Dockerfile',
                'security-module': 'KoreNet.API/Dockerfile',
                'compliance-module': 'KoreNet.API/Dockerfile',
                'koretunnel-module': 'KoreNet.API/Dockerfile',
                'flashloan-module': 'KoreNet.API/Dockerfile',
                'flashmint-module': 'KoreNet.API/Dockerfile',
                'unify-module': 'KoreNet.API/Dockerfile',
                'isdo-module': 'KoreNet.API/Dockerfile',
                'keymanager-module': 'KoreNet.API/Dockerfile',
                'smartcontract-module': 'KoreNet.API/Dockerfile',
                'governance-module': 'KoreNet.API/Dockerfile',
                'docs-module': 'KoreNet.API/Dockerfile'
            }
            
            if name in dockerfile_mappings:
                dockerfile = dockerfile_mappings[name]
            else:
                alt_dockerfiles = [
                    f"{name.replace('-', '.').title()}/Dockerfile",
                    f"{name.replace('-module', '').replace('-', '.').title()}.Module/Dockerfile",
                    f"Infrastructure/helm/korenet-umbrella/charts/{name}/Dockerfile",
                    f"modules/{name}/Dockerfile",
                    f"src/{name}/Dockerfile"
                ]
                
                dockerfile_found = False
                for alt_dockerfile in alt_dockerfiles:
                    if os.path.exists(alt_dockerfile):
                        dockerfile = alt_dockerfile
                        dockerfile_found = True
                        break
                
                if not dockerfile_found:
                    return f"⚠️ {name}: Dockerfile not found at {dockerfile} or alternatives"
        
        build_cmd = f"docker build -t {image_name} -f {dockerfile} . --no-cache"
        build_result = subprocess.run(build_cmd, shell=True, capture_output=True, text=True)
        
        if build_result.returncode != 0:
            return f"❌ {name}: Build failed - {build_result.stderr[:200]}"
        
        push_cmd = f"docker push {image_name}"
        push_result = subprocess.run(push_cmd, shell=True, capture_output=True, text=True)
        
        if push_result.returncode != 0:
            return f"❌ {name}: Push failed - {push_result.stderr[:200]}"
        
        elapsed = time.time() - start_time
        return f"✅ {name}: Built and pushed successfully ({elapsed:.1f}s)"
        
    except Exception as e:
        elapsed = time.time() - start_time
        return f"❌ {name}: Exception - {str(e)[:200]} ({elapsed:.1f}s)"

def get_failing_modules():
    """Get list of modules that are failing due to missing images"""
    try:
        cmd = "kubectl get pods -n korenet --field-selector=status.phase!=Running -o json"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode != 0:
            print("⚠️ Could not get pod status, building all modules")
            return None
        
        pods_data = json.loads(result.stdout)
        failing_modules = set()
        
        for pod in pods_data.get('items', []):
            pod_name = pod['metadata']['name']
            status = pod.get('status', {})
            
            for container_status in status.get('containerStatuses', []):
                waiting = container_status.get('state', {}).get('waiting', {})
                reason = waiting.get('reason', '')
                
                if reason in ['ImagePullBackOff', 'ErrImagePull']:
                    module_name = pod_name.rsplit('-', 2)[0]
                    failing_modules.add(module_name)
        
        return list(failing_modules)
        
    except Exception as e:
        print(f"⚠️ Error getting failing modules: {e}")
        return None

if __name__ == "__main__":
    print("🚀 Building Missing KoreNet Container Images in Parallel")
    print("=" * 70)
    
    if not authenticate_acr():
        exit(1)
    
    try:
        with open('modules.json', 'r') as f:
            modules_data = json.load(f)
    except Exception as e:
        print(f"❌ Failed to load modules.json: {e}")
        exit(1)
    
    failing_modules = get_failing_modules()
    
    if failing_modules:
        print(f"🎯 Building {len(failing_modules)} failing modules: {', '.join(failing_modules)}")
        modules_to_build = [m for m in modules_data['korenet_modules'] 
                           if m['name'] in failing_modules]
    else:
        print(f"🎯 Building all {len(modules_data['korenet_modules'])} modules")
        modules_to_build = modules_data['korenet_modules']
    
    if not modules_to_build:
        print("✅ No modules to build")
        exit(0)
    
    print(f"\n🔨 Starting parallel build of {len(modules_to_build)} modules...")
    start_time = time.time()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(build_and_push_image, module) 
                  for module in modules_to_build]
        
        results = []
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            print(result)
            results.append(result)
    
    total_time = time.time() - start_time
    successful = len([r for r in results if r.startswith('✅')])
    failed = len([r for r in results if r.startswith('❌')])
    warnings = len([r for r in results if r.startswith('⚠️')])
    
    print(f"\n📊 Build Summary:")
    print(f"   ✅ Successful: {successful}")
    print(f"   ❌ Failed: {failed}")
    print(f"   ⚠️ Warnings: {warnings}")
    print(f"   ⏱️ Total time: {total_time:.1f}s")
    print(f"   📦 Images built: {successful}/{len(modules_to_build)}")
    
    if failed > 0:
        print(f"\n❌ {failed} builds failed. Check logs above for details.")
        exit(1)
    else:
        print(f"\n✅ All {successful} images built and pushed successfully!")

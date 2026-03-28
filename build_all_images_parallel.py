#!/usr/bin/env python3
import subprocess
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys

# Core services to build
services = [
    {"name": "fabric-data", "path": "Fabric.Data", "dockerfile": "Fabric.Data/Dockerfile"},
    {"name": "korenet-api", "path": "KoreNet.API", "dockerfile": "KoreNet.API/Dockerfile"},
    {"name": "koreid", "path": "KoreID.Module", "dockerfile": "KoreID.Module/Dockerfile"},
    {"name": "korevalues", "path": "KoreValues.Module", "dockerfile": "KoreValues.Module/Dockerfile"},
    {"name": "korepulse", "path": "KorePulse.Module", "dockerfile": "KorePulse.Module/Dockerfile"},
    {"name": "stablecoin", "path": "Stablecoin.Module", "dockerfile": "Stablecoin.Module/Dockerfile"},
    {"name": "koresettlement", "path": "KoreSettlement.Module", "dockerfile": "KoreSettlement.Module/Dockerfile"},
    {"name": "lick", "path": "LICK.Module", "dockerfile": "LICK.Module/Dockerfile"},
    {"name": "koredoctor", "path": "KoreDoctor.Module", "dockerfile": "KoreDoctor.Module/Dockerfile"},
    {"name": "sentinel", "path": "Sentinel", "dockerfile": "Sentinel/Dockerfile"},
]

VERSION = "77777.7.7"
REGISTRY = "korenetsacr.azurecr.io"

def build_and_push_image(service):
    name = service["name"]
    dockerfile = service["dockerfile"]
    image_name = f"{REGISTRY}/{name}:{VERSION}"
    
    print(f"Building {name}...")
    
    # Build
    build_cmd = [
        "docker", "build",
        "-t", image_name,
        "-f", dockerfile,
        "."
    ]
    
    try:
        result = subprocess.run(build_cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            return {"service": name, "status": "build_failed", "error": result.stderr}
        
        print(f"Pushing {name}...")
        # Push
        push_cmd = ["docker", "push", image_name]
        result = subprocess.run(push_cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            return {"service": name, "status": "push_failed", "error": result.stderr}
        
        return {"service": name, "status": "success", "image": image_name}
    except Exception as e:
        return {"service": name, "status": "error", "error": str(e)}

# Login to ACR
print("Logging into Azure Container Registry...")
subprocess.run(["az", "acr", "login", "--name", "korenetsacr"], check=True)

# Build in parallel with 10 workers
results = []
with ThreadPoolExecutor(max_workers=10) as executor:
    futures = {executor.submit(build_and_push_image, svc): svc for svc in services}
    for future in as_completed(futures):
        result = future.result()
        results.append(result)
        status = result["status"]
        service = result["service"]
        if status == "success":
            print(f"✓ {service}: SUCCESS")
        else:
            print(f"✗ {service}: {status.upper()}")

# Summary
success_count = sum(1 for r in results if r["status"] == "success")
print(f"\n=== BUILD SUMMARY ===")
print(f"Total: {len(services)}")
print(f"Success: {success_count}")
print(f"Failed: {len(services) - success_count}")

sys.exit(0 if success_count == len(services) else 1)

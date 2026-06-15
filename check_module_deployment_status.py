#!/usr/bin/env python3
"""
Check Module Deployment Status
Verify which modules from modules.json are deployed and running
"""

import json
import subprocess


def get_deployed_modules():
    """Get list of currently deployed modules"""
    try:
        cmd = "kubectl get deployments -n korenet --no-headers -o custom-columns=NAME:.metadata.name"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"❌ Failed to get deployments: {result.stderr}")
            return []

        deployed = [
            line.strip() for line in result.stdout.strip().split("\n") if line.strip()
        ]
        return deployed

    except Exception as e:
        print(f"❌ Error getting deployed modules: {e}")
        return []


def get_running_pods():
    """Get list of running pods"""
    try:
        cmd = "kubectl get pods -n korenet --field-selector=status.phase=Running --no-headers -o custom-columns=NAME:.metadata.name"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"❌ Failed to get running pods: {result.stderr}")
            return []

        running = [
            line.strip() for line in result.stdout.strip().split("\n") if line.strip()
        ]
        return running

    except Exception as e:
        print(f"❌ Error getting running pods: {e}")
        return []


if __name__ == "__main__":
    print("🔍 Checking KoreNet Module Deployment Status")
    print("=" * 60)

    try:
        with open("modules.json", "r") as f:
            modules_data = json.load(f)
        total_modules = len(modules_data["korenet_modules"])
        print(f"📋 Total modules in registry: {total_modules}")
    except Exception as e:
        print(f"❌ Failed to load modules.json: {e}")
        exit(1)

    deployed_modules = get_deployed_modules()
    running_pods = get_running_pods()

    print(f"🚀 Deployed modules: {len(deployed_modules)}")
    print(f"✅ Running pods: {len(running_pods)}")

    module_names = [m["name"] for m in modules_data["korenet_modules"]]
    missing_modules = []

    for module_name in module_names:
        deployed = any(
            module_name in dep
            or module_name.replace("-", "") in dep
            or dep.startswith(module_name)
            or dep.endswith(module_name)
            for dep in deployed_modules
        )

        if not deployed:
            missing_modules.append(module_name)

    if missing_modules:
        print(f"\n⚠️ Missing modules ({len(missing_modules)}):")
        for i, module in enumerate(missing_modules[:20], 1):
            print(f"   {i:2d}. {module}")
        if len(missing_modules) > 20:
            print(f"   ... and {len(missing_modules) - 20} more")
    else:
        print(f"\n✅ All {total_modules} modules appear to be deployed!")

    print(f"\n📊 Deployment Summary:")
    print(f"   📋 Registry modules: {total_modules}")
    print(f"   🚀 Deployed: {len(deployed_modules)}")
    print(f"   ✅ Running: {len(running_pods)}")
    print(f"   ⚠️ Missing: {len(missing_modules)}")

    print(f"\n🚀 Sample deployed modules:")
    for i, module in enumerate(deployed_modules[:10], 1):
        print(f"   {i:2d}. {module}")
    if len(deployed_modules) > 10:
        print(f"   ... and {len(deployed_modules) - 10} more")

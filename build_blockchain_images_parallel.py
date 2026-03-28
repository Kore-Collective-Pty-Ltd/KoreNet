#!/usr/bin/env python3
"""
Build missing blockchain module container images in parallel for KoreNet v77777.7.7
Focus on core blockchain modules with known Dockerfile paths
"""

import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor


def build_and_push_image(module_name, dockerfile_path):
    """Build and push a single container image"""
    try:
        print(f"🔨 Building {module_name}...")

        build_result = subprocess.run(
            [
                "docker",
                "build",
                "-t",
                f"korenetsacr.azurecr.io/{module_name}:77777.7.7",
                "-f",
                dockerfile_path,
                ".",
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        if build_result.returncode == 0:
            print(f"✅ {module_name}: Build successful, pushing...")

            push_result = subprocess.run(
                ["docker", "push", f"korenetsacr.azurecr.io/{module_name}:77777.7.7"],
                capture_output=True,
                text=True,
                timeout=180,
            )

            if push_result.returncode == 0:
                print(f"✅ {module_name}: Built and pushed successfully")
                return True
            else:
                print(f"❌ {module_name}: Push failed - {push_result.stderr[:200]}")
                return False
        else:
            print(f"❌ {module_name}: Build failed - {build_result.stderr[:200]}")
            return False

    except subprocess.TimeoutExpired:
        print(f"❌ {module_name}: Build timeout")
        return False
    except Exception as e:
        print(f"❌ {module_name}: Exception - {str(e)[:200]}")
        return False


def main():
    print("🚀 Building Missing Blockchain Module Images for KoreNet v77777.7.7")
    print("=" * 70)

    modules_to_build = [
        ("korebridge", "KoreBridge.Module/Dockerfile"),
        ("koreoracle", "KoreOracle.Module/Dockerfile"),
        ("korerouter", "KoreRouter.Module/Dockerfile"),
        ("stablecoin", "Stablecoin.Module/Dockerfile"),
        ("treasury", "Treasury.Module/Dockerfile"),
        ("atomicswap", "AtomicSwap.Module/Dockerfile"),
        ("koredoctor", "KoreDoctor.Module/Dockerfile"),
        ("korehq", "KoreHQ.Module/Dockerfile"),
    ]

    print(f"🎯 Building {len(modules_to_build)} blockchain modules...")

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(build_and_push_image, name, path)
            for name, path in modules_to_build
        ]
        results = [f.result() for f in futures]

    successful = sum(results)
    failed = len(results) - successful

    print(f"\n📊 Build Summary:")
    print(f"   ✅ Successful: {successful}")
    print(f"   ❌ Failed: {failed}")
    print(f"   📦 Total modules: {len(modules_to_build)}")

    if successful > 0:
        print(f"\n🎉 Successfully built {successful} blockchain module images!")

    if failed > 0:
        print(f"\n⚠️ {failed} builds failed. Check logs above for details.")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())

#!/usr/bin/env python3
"""
Check what capabilities are available in the korenet-api pod for server-side execution.
"""

import subprocess
import json


def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=60
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1


def check_pod_python_packages():
    """Check what Python packages are available in the pod"""
    pod_name = "korenet-umbrella-korenet-api-5fd95996cc-9wszx"

    check_script = """
import sys
print("Python version:", sys.version)
print("Python executable:", sys.executable)

packages_to_check = ["jwt", "requests", "json", "time", "hashlib", "hmac", "base64"]
available_packages = []
missing_packages = []

for package in packages_to_check:
    try:
        __import__(package)
        available_packages.append(package)
    except ImportError:
        missing_packages.append(package)

print("Available packages:", available_packages)
print("Missing packages:", missing_packages)

try:
    import urllib.request
    print("urllib.request available: Yes")
except ImportError:
    print("urllib.request available: No")
"""

    write_cmd = f"kubectl exec -n korenet {pod_name} -- sh -c 'cat > /tmp/check_capabilities.py << \"EOF\"\n{check_script}\nEOF'"
    stdout, stderr, code = run_kubectl_command(write_cmd)

    if code != 0:
        print(f"Failed to write script: {stderr}")
        return

    exec_cmd = (
        f"kubectl exec -n korenet {pod_name} -- python3 /tmp/check_capabilities.py"
    )
    stdout, stderr, code = run_kubectl_command(exec_cmd)

    print("Pod Python Capabilities Check:")
    print("=" * 50)
    if code == 0:
        print(stdout)
    else:
        print(f"Error: {stderr}")
        print(f"Output: {stdout}")


def check_pod_network_access():
    """Check if the pod can make network requests"""
    pod_name = "korenet-umbrella-korenet-api-5fd95996cc-9wszx"

    test_cmd = f"kubectl exec -n korenet {pod_name} -- curl -s -w 'HTTP_CODE:%{{http_code}}' http://api.korenet.cloud/health"
    stdout, stderr, code = run_kubectl_command(test_cmd)

    print("\nPod Network Access Check:")
    print("=" * 50)
    print(f"Local API health check: {stdout}")

    test_transfer_cmd = f"kubectl exec -n korenet {pod_name} -- curl -s -w 'HTTP_CODE:%{{http_code}}' -X GET http://api.korenet.cloud/api/transfer"
    stdout, stderr, code = run_kubectl_command(test_transfer_cmd)
    print(f"Transfer endpoint access: {stdout}")


if __name__ == "__main__":
    check_pod_python_packages()
    check_pod_network_access()

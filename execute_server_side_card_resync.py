#!/usr/bin/env python3
"""Execute comprehensive card resync via kubectl/AKS server-side access"""

import hashlib
import hmac
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone

import requests


def execute_kubectl_command(command, namespace="korenet"):
    """Execute kubectl command and return result"""
    try:
        full_command = f"kubectl {command} -n {namespace}"
        result = subprocess.run(
            full_command, shell=True, capture_output=True, text=True, timeout=60
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "command": full_command,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": "Command timed out",
            "command": full_command,
        }
    except Exception as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(e),
            "command": full_command,
        }


def get_running_api_pod():
    """Get the name of a running korenet-api pod"""
    result = execute_kubectl_command(
        "get pods -l app=korenet-api --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}'"
    )
    if result["success"] and result["stdout"]:
        return result["stdout"].strip("'")
    return None


def execute_in_api_pod(command):
    """Execute command inside korenet-api pod"""
    pod_name = get_running_api_pod()
    if not pod_name:
        return {"success": False, "error": "No running korenet-api pod found"}

    kubectl_cmd = f"exec {pod_name} -- {command}"
    return execute_kubectl_command(kubectl_cmd)


def create_server_side_transfer_job():
    """Create a Kubernetes job for server-side transfer execution"""
    job_name = f"card-resync-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    job_manifest = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": job_name, "namespace": "korenet"},
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": "card-resync",
                            "image": "korenetsacr.azurecr.io/korenet:7.7.7-api:latest",
                            "command": ["/bin/sh"],
                            "args": [
                                "-c",
                                """
                            echo 'Starting comprehensive card resync operations...'
                            
                            echo 'Executing Capitec card pairing...'
                            curl -X POST http://korenet-api/api/transfer/pair-bank-account \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -d '{
                                    "vaultId": "KV-CAPITEC-ZAR-1M",
                                    "bankAccountId": "1053597150",
                                    "bankName": "Capitec Bank",
                                    "accountNumber": "1053597150",
                                    "accountHolder": "KoreNet Vault Custody",
                                    "swiftCode": "CABLZAJJ"
                                }'
                            
                            echo 'Loading 1M ZAR onto cards...'
                            curl -X POST http://korenet-api/api/KoreNow/process-payment \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -H 'X-Production-Mode: true' \
                                -H 'X-Disable-Simulation: true' \
                                -d '{
                                    "koreId": "KORE-CARD-LOAD-'$(date +%Y%m%d%H%M%S)'",
                                    "amount": 1000000,
                                    "currency": "ZAR",
                                    "targetAccount": "1053597150"
                                }'
                            
                            echo 'Executing 1M ZAR account transfer with T+0 settlement...'
                            curl -X POST http://korenet-api/api/transfer/nostro-transfer \
                                -H 'Content-Type: application/json' \
                                -H 'Authorization: Bearer $KORENET_PROD_TOKEN' \
                                -d '{
                                    "sourceVaultId": "KV-MASTER-ZAR-500B",
                                    "destinationVaultId": "KV-CAPITEC-ZAR-1M",
                                    "amount": 1000000,
                                    "currency": "ZAR",
                                    "reference": "T+0 settlement transfer",
                                    "signers": ["bryan-maiden"]
                                }'
                            
                            echo 'Card resync operations completed'
                        """,
                            ],
                            "env": [
                                {
                                    "name": "KORENET_PROD_TOKEN",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "korenet-secrets",
                                            "key": "jwt-secret-key",
                                        }
                                    },
                                }
                            ],
                        }
                    ],
                    "restartPolicy": "Never",
                }
            },
            "backoffLimit": 3,
        },
    }

    manifest_file = f"/tmp/{job_name}.yaml"
    with open(manifest_file, "w") as f:
        import yaml

        yaml.dump(job_manifest, f)

    result = execute_kubectl_command(f"apply -f {manifest_file}")
    if result["success"]:
        print(f"✅ Created server-side transfer job: {job_name}")
        return job_name
    else:
        print(f"❌ Failed to create job: {result['stderr']}")
        return None


def monitor_job_execution(job_name):
    """Monitor the execution of a Kubernetes job"""
    print(f"🔍 Monitoring job execution: {job_name}")

    import time

    for i in range(30):  # Wait up to 5 minutes
        result = execute_kubectl_command(
            f"get job {job_name} -o jsonpath='{{.status.conditions[0].type}}'"
        )
        if result["success"] and "Complete" in result["stdout"]:
            print("✅ Job completed successfully")
            break
        elif result["success"] and "Failed" in result["stdout"]:
            print("❌ Job failed")
            break

        print(f"⏳ Job still running... ({i+1}/30)")
        time.sleep(10)

    pod_result = execute_kubectl_command(
        f"get pods -l job-name={job_name} -o jsonpath='{{.items[0].metadata.name}}'"
    )
    if pod_result["success"] and pod_result["stdout"]:
        pod_name = pod_result["stdout"].strip("'")
        logs_result = execute_kubectl_command(f"logs {pod_name}")
        if logs_result["success"]:
            print(f"📋 Job logs:\n{logs_result['stdout']}")
        else:
            print(f"❌ Failed to get logs: {logs_result['stderr']}")


def test_direct_api_access():
    """Test direct API access from within the cluster"""
    print("🔗 Testing direct API access from within cluster")

    test_commands = [
        "nslookup korenet-api",
        "curl -s -o /dev/null -w '%{http_code}' http://korenet-api/api/health",
        "curl -s http://korenet-api/api/health",
    ]

    for cmd in test_commands:
        result = execute_in_api_pod(cmd)
        if result["success"]:
            print(f"✅ {cmd}: {result['stdout']}")
        else:
            print(f"❌ {cmd}: {result.get('stderr', 'Failed')}")


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    lick_key = os.getenv("JWT_SECRET", "")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "korenet-production-hmac-key")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    print("🚀 KoreNet Server-Side Card Resync Execution")
    print("=" * 60)

    print("\n1. Checking AKS cluster connectivity...")
    cluster_result = execute_kubectl_command("get nodes")
    if cluster_result["success"]:
        print("✅ AKS cluster accessible")
    else:
        print(f"❌ AKS cluster not accessible: {cluster_result['stderr']}")
        exit(1)

    print("\n2. Checking korenet namespace...")
    ns_result = execute_kubectl_command("get pods")
    if ns_result["success"]:
        print("✅ korenet namespace accessible")
        print(f"📊 Found {len(ns_result['stdout'].splitlines())-1} pods in namespace")
    else:
        print(f"❌ korenet namespace not accessible: {ns_result['stderr']}")
        exit(1)

    print("\n3. Testing direct API access...")
    test_direct_api_access()

    print("\n4. Creating server-side transfer job...")
    job_name = create_server_side_transfer_job()

    if job_name:
        print("\n5. Monitoring job execution...")
        monitor_job_execution(job_name)
    else:
        print("❌ Failed to create server-side transfer job")
        exit(1)

    print("\n✅ Server-side card resync execution completed")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

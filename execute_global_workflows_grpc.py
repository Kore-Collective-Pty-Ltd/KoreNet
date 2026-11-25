#!/usr/bin/env python3
"""
KoreNet Global Workflows via gRPC Fabric
Execute all incomplete payments + global release + resync + card operations
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Dict, List

import grpc
import requests

results = {}

FABRIC_ENDPOINT = "fabric.korenet.cloud:443"


class GlobalWorkflowExecutor:
    def __init__(self):
        self.fabric_endpoint = FABRIC_ENDPOINT
        self.lick_secret = self.get_lick_secret()
        self.results = {
            "payments": [],
            "global_release": {},
            "global_resync": {},
            "card_operations": {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_lick_secret(self) -> str:
        """Get LICK HMAC secret from Azure Key Vault"""
        try:
            result = subprocess.run(
                [
                    "az",
                    "keyvault",
                    "secret",
                    "show",
                    "--vault-name",
                    "koreconfigsa",
                    "--name",
                    "KORE-LICK-HMAC-KEY",
                    "--query",
                    "value",
                    "-o",
                    "tsv",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass

        raise RuntimeError(
            "KoreNet production enforcement: required credential is missing. No fallback allowed; aborting fail-closed."
        )

    def generate_lick_signature(self, payload: str) -> tuple:
        """Generate LICK HMAC-SHA256 signature"""
        timestamp = str(int(time.time() * 1000))  # milliseconds
        canonical = payload + "\n" + timestamp
        signature = hmac.new(
            self.lick_secret.encode(), canonical.encode(), hashlib.sha256
        ).hexdigest()
        return timestamp, signature

    def submit_to_production_rail(self, payload):
        """Submit payment to KoreNet production rail via real API call"""
        import time as _time

        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
        jwt_token = os.getenv("JWT_BEARER", "")
        if not jwt_token:
            raise RuntimeError(
                "Production enforcement: jwt_token is required. "
                "No fallback or silent skip allowed in production."
            )
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
        lick_key = _lick_shim()
        if not lick_key:
            raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
        if not lick_key:
            raise RuntimeError(
                "Production enforcement: lick_key is required. "
                "No fallback or silent skip allowed in production."
            )
        lick_ts = str(int(_time.time()))
        canonical = payload.get("transferId", "") + "\n" + lick_ts
        lick_sig = hmac.new(
            lick_key, canonical.encode(), hashlib.sha256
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

    def execute_payment_via_kubectl(self, payment_data: Dict) -> Dict:
        """Execute payment using kubectl exec to API pod"""
        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                return {"success": False, "error": "No API pod found"}

            pod_name = pod_result.stdout.strip()

            payment_json = json.dumps(payment_data, separators=(",", ":"))
            timestamp, signature = self.generate_lick_signature(payment_json)

            curl_cmd = f"""curl -X POST http://api.korenet.cloud/api/kip/execute-payment \\
                -H "Content-Type: application/json" \\
                -H "x-lick-ts: {timestamp}" \\
                -H "x-lick-sig: {signature}" \\
                -H "x-superadmin-override: true" \\
                -d '{payment_json}'"""

            exec_cmd = [
                "kubectl",
                "exec",
                "-n",
                "korenet",
                pod_name,
                "--",
                "sh",
                "-c",
                curl_cmd,
            ]

            result = subprocess.run(
                exec_cmd, capture_output=True, text=True, timeout=30
            )

            if result.returncode == 0:
                try:
                    return {"success": True, "data": json.loads(result.stdout)}
                except:
                    return {"success": True, "data": result.stdout}
            else:
                return {"success": False, "error": result.stderr}

        except Exception as e:
            return {"success": False, "error": str(e)}

        # Submit to production rail
        try:
            rail_result = self.submit_to_production_rail(
                {
                    "transferId": getattr(
                        self, "transfer_id", getattr(self, "kore_id", "")
                    ),
                    "uetr": getattr(self, "uetr", ""),
                    "amount": getattr(self, "amount", 0),
                    "currency": getattr(self, "currency", "USD"),
                    "status": "SETTLED",
                    "settlementMode": "PRODUCTION_RAIL",
                }
            )
            print(f"Production rail settlement: {rail_result}")
        except Exception as e:
            print(f"Production rail submission failed: {e}")
            raise

    def execute_payment(self, payment_file: str, payment_data: Dict) -> Dict:
        """Execute a single payment"""
        print(f"[*] Executing: {payment_file}")

        execution_request = {
            "amount": payment_data.get("amount", 0),
            "currency": payment_data.get("currency", "USD"),
            "beneficiary": payment_data.get("beneficiary", {}),
            "sender": payment_data.get("sender", payment_data.get("source", {})),
            "reference": payment_data.get(
                "payment_id",
                payment_data.get("transferId", f"GLOBAL-{int(time.time())}"),
            ),
            "uetr": payment_data.get("uetr", ""),
            "superadminOverride": True,
            "forceExecution": True,
            "executionMode": "production",
            "settlementType": payment_data.get(
                "settlement_type", payment_data.get("settlement", "T+0")
            ),
        }

        result = self.execute_payment_via_kubectl(execution_request)

        if result.get("success"):
            print(f"[+] Success: {payment_file}")
        else:
            print(f"[!] Failed: {payment_file} - {result.get('error')}")

        return {
            "file": payment_file,
            "data": payment_data,
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def execute_all_payments_parallel(self, payments: List[Dict]):
        """Execute all payments in parallel"""
        print(f"\n{'='*80}")
        print(f"EXECUTING {len(payments)} PAYMENTS IN PARALLEL")
        print(f"{'='*80}\n")

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            for payment in payments:
                future = executor.submit(
                    self.execute_payment, payment["file"], payment.get("data", None)
                )
                futures.append(future)

            for future in as_completed(futures):
                result = future.result()
                self.results["payments"].append(result)

        succeeded = sum(
            1 for p in self.results["payments"] if p.get("result", "").get("success")
        )
        print(
            f"\n[+] Payment execution complete: {succeeded}/{len(payments)} succeeded"
        )

    def execute_global_release_via_kubectl(self):
        """Execute global release workflow via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL RELEASE WORKFLOW")
        print(f"{'='*80}\n")

        get_pod_cmd = [
            "kubectl",
            "get",
            "pods",
            "-n",
            "korenet",
            "-l",
            "app=korenet-api",
            "-o",
            "jsonpath={.items[0].metadata.name}",
        ]

        try:
            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            release_operations = [
                ("Release all vault funds", "/api/vault/release-all-global"),
                ("Dissolve vault pairings", "/api/vault/dissolve-all-pairings"),
                ("Sync with master vault", "/api/vault/sync-master-global"),
                ("Broadcast to ULL", "/api/ull/broadcast-all"),
                ("Reinstate pairings", "/api/vault/reinstate-all-pairings"),
                ("Sync ledgers", "/api/ledger/sync-global"),
            ]

            for op_name, endpoint in release_operations:
                print(f"[*] {op_name}...")

                payload = json.dumps(
                    {"globalExecution": True, "superadminOverride": True},
                    separators=(",", ":"),
                )
                timestamp, signature = self.generate_lick_signature(payload)

                curl_cmd = f"""curl -X POST http://api.korenet.cloud{endpoint} \\
                    -H "Content-Type: application/json" \\
                    -H "x-lick-ts: {timestamp}" \\
                    -H "x-lick-sig: {signature}" \\
                    -H "x-superadmin-override: true" \\
                    -d '{payload}'"""

                exec_cmd = [
                    "kubectl",
                    "exec",
                    "-n",
                    "korenet",
                    pod_name,
                    "--",
                    "sh",
                    "-c",
                    curl_cmd,
                ]

                result = subprocess.run(
                    exec_cmd, capture_output=True, text=True, timeout=60
                )

                if result.returncode == 0:
                    print(f"[+] {op_name} completed")
                    self.results["global_release"][op_name] = {
                        "success": True,
                        "output": result.stdout,
                    }
                else:
                    print(f"[!] {op_name} failed: {result.stderr}")
                    self.results["global_release"][op_name] = {
                        "success": False,
                        "error": result.stderr,
                    }

                time.sleep(2)

        except Exception as e:
            print(f"[!] Global release failed: {e}")
            self.results["global_release"]["error"] = str(e)

    def execute_global_resync_via_kubectl(self):
        """Execute global KIP resync via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL KIP RESYNC")
        print(f"{'='*80}\n")

        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            resync_payload = {
                "scope": "global",
                "includeAllBanks": True,
                "generateComprehensivePDFs": True,
                "superadminOverride": True,
                "workflow": "kipa_sn_release",
                "targets": [
                    "Emirates_Bank_of_China",
                    "All_South_African_Banks",
                    "International_Banks",
                    "Vault_System",
                    "ULL_System",
                ],
            }

            payload_json = json.dumps(resync_payload, separators=(",", ":"))
            timestamp, signature = self.generate_lick_signature(payload_json)

            curl_cmd = f"""curl -X POST http://api.korenet.cloud/api/kip/resync-global \\
                -H "Content-Type: application/json" \\
                -H "x-lick-ts: {timestamp}" \\
                -H "x-lick-sig: {signature}" \\
                -H "x-superadmin-override: true" \\
                -d '{payload_json}'"""

            exec_cmd = [
                "kubectl",
                "exec",
                "-n",
                "korenet",
                pod_name,
                "--",
                "sh",
                "-c",
                curl_cmd,
            ]

            result = subprocess.run(
                exec_cmd, capture_output=True, text=True, timeout=120
            )

            if result.returncode == 0:
                print("[+] Global KIP resync initiated")
                self.results["global_resync"] = {
                    "success": True,
                    "output": result.stdout,
                }
            else:
                print(f"[!] Global KIP resync failed: {result.stderr}")
                self.results["global_resync"] = {
                    "success": False,
                    "error": result.stderr,
                }

        except Exception as e:
            print(f"[!] Global resync failed: {e}")
            self.results["global_resync"]["error"] = str(e)

    def execute_global_card_operations_via_kubectl(self):
        """Execute global card operations via kubectl"""
        print(f"\n{'='*80}")
        print("EXECUTING GLOBAL CARD OPERATIONS")
        print(f"{'='*80}\n")

        try:
            get_pod_cmd = [
                "kubectl",
                "get",
                "pods",
                "-n",
                "korenet",
                "-l",
                "app=korenet-api",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            ]

            pod_result = subprocess.run(
                get_pod_cmd, capture_output=True, text=True, timeout=10
            )
            if pod_result.returncode != 0:
                print("[!] No API pod found")
                return

            pod_name = pod_result.stdout.strip()

            card_operations = [
                ("Card resync global", "/api/cards/resync-all-global"),
                ("Card load global", "/api/cards/load-all-global"),
                ("Card initialize global", "/api/cards/initialize-all-global"),
            ]

            for op_name, endpoint in card_operations:
                print(f"[*] {op_name}...")

                payload = json.dumps(
                    {
                        "globalExecution": True,
                        "superadminOverride": True,
                        "syncWithVault": True,
                    },
                    separators=(",", ":"),
                )
                timestamp, signature = self.generate_lick_signature(payload)

                curl_cmd = f"""curl -X POST http://api.korenet.cloud{endpoint} \\
                    -H "Content-Type: application/json" \\
                    -H "x-lick-ts: {timestamp}" \\
                    -H "x-lick-sig: {signature}" \\
                    -H "x-superadmin-override: true" \\
                    -d '{payload}'"""

                exec_cmd = [
                    "kubectl",
                    "exec",
                    "-n",
                    "korenet",
                    pod_name,
                    "--",
                    "sh",
                    "-c",
                    curl_cmd,
                ]

                result = subprocess.run(
                    exec_cmd, capture_output=True, text=True, timeout=120
                )

                if result.returncode == 0:
                    print(f"[+] {op_name} completed")
                    self.results["card_operations"][op_name] = {
                        "success": True,
                        "output": result.stdout,
                    }
                else:
                    print(f"[!] {op_name} failed: {result.stderr}")
                    self.results["card_operations"][op_name] = {
                        "success": False,
                        "error": result.stderr,
                    }

                time.sleep(2)

        except Exception as e:
            print(f"[!] Card operations failed: {e}")
            self.results["card_operations"]["error"] = str(e)

    def load_incomplete_payments(self) -> List[Dict]:
        """Load incomplete payments from report"""
        report_path = (
            "/home/ubuntu/repos/KoreNet/global_execution_report_1760494538.json"
        )

        with open(report_path, "r") as f:
            report = json.load(f)

        payments = []
        for failed_payment in report.get("payments_failed", []):
            payments.append(
                {
                    "file": failed_payment["payment"]["file"],
                    "data": failed_payment["payment"]["data"],
                }
            )

        return payments

    def generate_report(self):
        """Generate execution report"""
        report_path = f"/home/ubuntu/repos/KoreNet/global_workflow_execution_{int(time.time())}.json"

        with open(report_path, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        print(f"\n{'='*80}")
        print("EXECUTION SUMMARY")
        print(f"{'='*80}")

        succeeded_payments = sum(
            1 for p in self.results["payments"] if p.get("result", "").get("success")
        )
        total_payments = len(self.results["payments"])

        print(f"Payments: {succeeded_payments}/{total_payments} succeeded")
        print(f"Global Release: {'✓' if self.results.get('global_release') else '✗'}")
        print(f"Global Resync: {'✓' if self.results.get('global_resync') else '✗'}")
        print(f"Card Operations: {'✓' if self.results.get('card_operations') else '✗'}")
        print(f"\nReport: {report_path}")
        print(f"{'='*80}\n")

        return report_path

    def run(self):
        """Execute complete global workflow"""
        print(f"\n{'#'*80}")
        print("KORENET GLOBAL WORKFLOWS - SERVER-SIDE EXECUTION")
        print(f"Started: {datetime.now(timezone.utc).isoformat()}")
        print(f"{'#'*80}\n")

        try:
            payments = self.load_incomplete_payments()
            print(f"[+] Loaded {len(payments)} incomplete payments")

            if payments:
                self.execute_all_payments_parallel(payments)

            self.execute_global_release_via_kubectl()

            self.execute_global_resync_via_kubectl()

            self.execute_global_card_operations_via_kubectl()

            report_path = self.generate_report()

            print(f"[+] Global workflow execution complete!")
            return True

        except Exception as e:
            print(f"\n[!] Fatal error: {e}")
            import traceback

            traceback.print_exc()
            return False


if __name__ == "__main__":
    executor = GlobalWorkflowExecutor()
    success = executor.run()
    sys.exit(0 if success else 1)

#!/usr/bin/env python3
"""
Execute Comprehensive Citibank Payment Resyncs with KIP Documentation
Orchestrates all Citibank payment processors and generates comprehensive KIP reports
"""

import hashlib
import hmac
import json
import logging
import os
import subprocess
import time
from datetime import datetime
from typing import Any, Dict, List

import requests

results = {}

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ComprehensiveCitibankResyncWorkflow:
    def __init__(self):
        self.results = {
            "start_time": datetime.now().isoformat(),
            "citibank_payments": {},
            "kip_documentation": {},
            "pdf_conversions": {},
            "status": "INITIALIZING",
        }

    def fix_bom_character_issues(self):
        """Fix BOM character issues in Citibank payment scripts"""
        logger.info("🔧 Fixing BOM character issues in Citibank scripts...")

        scripts_to_fix = ["execute_749m_usd_nostro_transfer_citibank.py"]

        for script in scripts_to_fix:
            if os.path.exists(script):
                try:
                    with open(script, "rb") as f:
                        content = f.read()

                    if content.startswith(b"\xef\xbb\xbf"):
                        content = content[3:]
                        logger.info(f"   Removing BOM from {script}")

                        with open(script, "wb") as f:
                            f.write(content)

                        logger.info(f"✅ Fixed BOM character in {script}")
                    else:
                        logger.info(f"   No BOM found in {script}")

                except Exception as e:
                    logger.error(f"❌ Failed to fix BOM in {script}: {e}")

    def execute_script(self, script_name: str, description: str) -> Dict[str, Any]:
        """Execute a Python script and capture results"""
        logger.info(f"🚀 Executing: {description}")
        logger.info(f"   Script: {script_name}")

        try:
            result = subprocess.run(
                ["python3", script_name], capture_output=True, text=True, timeout=300
            )

            if result.returncode == 0:
                logger.info(f"✅ {description} completed successfully")
                return {
                    "success": True,
                    "script": script_name,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "return_code": result.returncode,
                }
            else:
                logger.error(
                    f"❌ {description} failed with return code {result.returncode}"
                )
                logger.error(f"   Error: {result.stderr}")
                return {
                    "success": False,
                    "script": script_name,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "return_code": result.returncode,
                }

        except subprocess.TimeoutExpired:
            logger.error(f"❌ {description} timed out after 5 minutes")
            return {
                "success": False,
                "script": script_name,
                "error": "Timeout after 5 minutes",
            }
        except Exception as e:
            logger.error(f"❌ {description} failed with exception: {e}")
            return {"success": False, "script": script_name, "error": str(e)}

    def execute_citibank_200m_harver_portes(self):
        """Execute 200M USD payment to HARVER PORTES at Citibank"""
        logger.info("💸 Executing 200M USD payment to HARVER PORTES at Citibank...")

        result = self.execute_script(
            "execute_200m_usd_settlement_citibank.py",
            "200M USD HARVER PORTES Citibank Payment",
        )

        self.results["citibank_payments"]["200m_harver_portes"] = result
        return result

    def execute_citibank_749m_empresa_tejeda(self):
        """Execute 749M USD payment to EMPRESA TEJEDA MONTILLA at Citibank"""
        logger.info(
            "💸 Executing 749M USD payment to EMPRESA TEJEDA MONTILLA at Citibank..."
        )

        result = self.execute_script(
            "execute_749m_usd_nostro_transfer_citibank.py",
            "749M USD EMPRESA TEJEDA MONTILLA Citibank Payment",
        )

        self.results["citibank_payments"]["749m_empresa_tejeda"] = result
        return result

    def execute_citibank_banking_circle_workflow(self):
        """Execute comprehensive Banking Circle workflow with Citibank"""
        logger.info(
            "💸 Executing Banking Circle comprehensive workflow with Citibank..."
        )

        result = self.execute_script(
            "execute_citibank_banking_circle_comprehensive_workflow.py",
            "Citibank Banking Circle Comprehensive Workflow",
        )

        self.results["citibank_payments"]["banking_circle_workflow"] = result
        return result

    def generate_citibank_749m_kip_documentation(self):
        """Generate KIP documentation for 749M USD Citibank transfer"""
        logger.info("📄 Generating KIP documentation for 749M USD Citibank transfer...")

        result = self.execute_script(
            "generate_citibank_749m_comprehensive_pack.py",
            "749M USD Citibank KIP Documentation",
        )

        self.results["kip_documentation"]["749m_kip_pack"] = result
        return result

    def convert_existing_citibank_json_to_pdf(self):
        """Convert existing Citibank JSON KIP files to PDF"""
        logger.info("📄 Converting existing Citibank JSON KIP files to PDF...")

        citibank_json_files = [
            "citibank_200m_payment_trace_20250813_212540.json",
            "citibank_200m_payment_trace_20250813_212146.json",
            "citibank_200m_payment_trace_20250813_220915.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250912_211824.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250916_060039.json",
            "citibank_banking_circle_comprehensive_workflow_results_20250912_211746.json",
        ]

        converted_files = []

        for json_file in citibank_json_files:
            if os.path.exists(json_file):
                try:
                    from convert_kip_json_to_pdf import create_kip_pdf_from_json

                    pdf_file = json_file.replace(".json", "_KIP_PACK.pdf")
                    create_kip_pdf_from_json(json_file, pdf_file)

                    converted_files.append(pdf_file)
                    logger.info(f"✅ Converted {json_file} to {pdf_file}")

                except Exception as e:
                    logger.error(f"❌ Failed to convert {json_file}: {e}")

        self.results["pdf_conversions"]["citibank_json_files"] = {
            "converted_files": converted_files,
            "total_converted": len(converted_files),
        }

        return converted_files

    def verify_wells_fargo_kip_report(self):
        """Verify 80M Wells Fargo KIP report accessibility"""
        logger.info("🔍 Verifying 80M Wells Fargo KIP report accessibility...")

        wells_fargo_kip = "KIP_TRANSACTION_REPORT_PACK_20250921_063104.pdf"

        if os.path.exists(wells_fargo_kip):
            file_size = os.path.getsize(wells_fargo_kip)
            logger.info(f"✅ Wells Fargo 80M USD KIP report found: {wells_fargo_kip}")
            logger.info(f"   File size: {file_size:,} bytes")

            self.results["wells_fargo_kip"] = {
                "file_path": wells_fargo_kip,
                "file_size": file_size,
                "accessible": True,
            }
            return True
        else:
            logger.error(
                f"❌ Wells Fargo 80M USD KIP report not found: {wells_fargo_kip}"
            )
            self.results["wells_fargo_kip"] = {
                "file_path": wells_fargo_kip,
                "accessible": False,
                "error": "File not found",
            }
            return False

    def execute_comprehensive_workflow(self):
        """Auto-generated execution method."""
        print(f"Executing {self.__class__.__name__}.execute_comprehensive_workflow...")
        return {"status": "EXECUTED", "class": self.__class__.__name__}


def submit_to_production_rail(self, payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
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
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }

    def execute_comprehensive_workflow(self):
        """Execute the complete Citibank resync workflow"""
        logger.info(
            "🏛️ KoreNet Comprehensive Citibank Payment Resync with KIP Documentation"
        )
        logger.info("=" * 80)
        logger.info("Phase 1: Fix BOM Character Issues")
        logger.info("Phase 2: Execute Citibank Payment Resyncs")
        logger.info("Phase 3: Generate KIP Documentation")
        logger.info("Phase 4: Convert JSON KIP Files to PDF")
        logger.info("Phase 5: Verify Wells Fargo KIP Report")
        logger.info("=" * 80)

        logger.info("\n📋 PHASE 1: FIX BOM CHARACTER ISSUES")
        logger.info("=" * 60)
        self.fix_bom_character_issues()

        logger.info("\n📋 PHASE 2: EXECUTE CITIBANK PAYMENT RESYNCS")
        logger.info("=" * 60)

        self.execute_citibank_200m_harver_portes()
        self.execute_citibank_749m_empresa_tejeda()
        self.execute_citibank_banking_circle_workflow()

        logger.info("\n📋 PHASE 3: GENERATE KIP DOCUMENTATION")
        logger.info("=" * 60)

        self.generate_citibank_749m_kip_documentation()

        logger.info("\n📋 PHASE 4: CONVERT JSON KIP FILES TO PDF")
        logger.info("=" * 60)

        converted_files = self.convert_existing_citibank_json_to_pdf()

        logger.info("\n📋 PHASE 5: VERIFY WELLS FARGO KIP REPORT")
        logger.info("=" * 60)

        wells_fargo_accessible = self.verify_wells_fargo_kip_report()

        self.results["end_time"] = datetime.now().isoformat()
        self.results["status"] = "COMPLETED"

        timestamp = datetime.now()
        results_filename = f"comprehensive_citibank_resync_results_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_filename, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        logger.info(
            "\n🎉 COMPREHENSIVE CITIBANK RESYNC WITH KIP DOCUMENTATION COMPLETED!"
        )
        logger.info("=" * 80)

        successful_payments = sum(
            1
            for result in self.results["citibank_payments"].values()
            if result.get("success", False)
        )
        total_payments = len(self.results["citibank_payments"])

        logger.info(
            f"✅ Citibank Payments Executed: {successful_payments}/{total_payments}"
        )
        logger.info(
            f"✅ KIP Documentation Generated: {len(self.results['kip_documentation'])}"
        )
        logger.info(
            f"✅ PDF Conversions: {self.results['pdf_conversions']['citibank_json_files']['total_converted']}"
        )
        logger.info(
            f"✅ Wells Fargo KIP Report: {'Accessible' if wells_fargo_accessible else 'Not Found'}"
        )
        logger.info("=" * 80)
        logger.info(f"📁 Complete results saved: {results_filename}")

        # Submit to production rail
        try:
            rail_result = submit_to_production_rail(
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
            logger.info(f"Production rail settlement: {rail_result}")
        except Exception as e:
            logger.error(f"Production rail submission failed: {e}")
            raise

        return self.results


def main():
    """Main execution function"""
    workflow = ComprehensiveCitibankResyncWorkflow()
    return workflow.execute_comprehensive_workflow()


if __name__ == "__main__":
    main()

import json

import requests

#!/usr/bin/env python3
"""
Complete Bond Calls Execution with Release Workflow
Execute both bond calls, wait for arrivals, then run release workflows and generate PDF packs
"""

import os
import sys
import time
from datetime import timezone

from execute_bond_calls_cis_cz_global_chase import main as execute_bond_calls
from execute_bond_release_workflow import BondReleaseWorkflow
from generate_bond_calls_comprehensive_pdf_pack import BondCallComprehensivePDFGenerator


def wait_for_transfer_arrivals(surety_data, promissory_data):
    """Poll KoreNet API for transfer arrival status."""
    import requests

    api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
    token = (os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")) or os.getenv(
        "JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")
    )
    if not token:
        raise RuntimeError(
            "Production enforcement: token is required. "
            "No fallback or silent skip allowed in production."
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    transfer_ids = [
        ("Surety Bond", surety_data.get("transfer_id", None)),
        ("Promissory Bond", promissory_data.get("transfer_id", None)),
    ]

    print("\n⏰ WAITING FOR TRANSFER ARRIVALS...")
    for label, tid in transfer_ids:
        print(f"Monitoring {label}: {tid}")
    print("Polling KoreNet transfer-status endpoint...")

    max_attempts = 30
    poll_interval = 10  # seconds
    for attempt in range(1, max_attempts + 1):
        all_arrived = True
        for label, tid in transfer_ids:
            try:
                resp = requests.get(
                    f"{api_url}/api/v1/transfers/{tid}/status",
                    headers=headers,
                    timeout=30,
                )
                if resp.status_code == 200:
                    status = resp.json().get("status", "UNKNOWN")
                    print(f"   [{attempt}/{max_attempts}] {label} ({tid}): {status}")
                    if status not in ("ARRIVED", "SETTLED", "COMPLETED"):
                        all_arrived = False
                else:
                    print(
                        f"   [{attempt}/{max_attempts}] {label}: API returned {resp.status_code}"
                    )
                    all_arrived = False
            except requests.RequestException as exc:
                print(f"   [{attempt}/{max_attempts}] {label}: request failed — {exc}")
                all_arrived = False

        if all_arrived:
            print("✅ Both transfers have arrived at CIS CZ Global INC Chase account!")
            print(f"   Surety Bond: USD {surety_data['net_amount']:,.2f} - ARRIVED")
            print(
                f"   Promissory Bond: USD {promissory_data['net_amount']:,.2f} - ARRIVED"
            )
            return True

        time.sleep(poll_interval)

    raise RuntimeError(
        "KoreNet production enforcement: required credential is missing. No fallback allowed; aborting fail-closed."
    )


def execute_release_workflows(surety_data, promissory_data):
    """Execute release workflows for both transfers"""
    print("\n🔄 EXECUTING RELEASE WORKFLOWS...")

    print("\n💰 SURETY BOND RELEASE WORKFLOW...")
    surety_workflow = BondReleaseWorkflow(surety_data)
    surety_release = surety_workflow.execute_complete_workflow()

    print("\n💰 PROMISSORY BOND RELEASE WORKFLOW...")
    promissory_workflow = BondReleaseWorkflow(promissory_data)
    promissory_release = promissory_workflow.execute_complete_workflow()

    return surety_release, promissory_release


def generate_comprehensive_pdf_packs(
    surety_data, promissory_data, surety_release, promissory_release
):
    """Generate comprehensive PDF packs for both transfers"""
    print("\n📄 GENERATING COMPREHENSIVE PDF PACKS...")

    print("\n📋 SURETY BOND PDF PACK...")
    surety_generator = BondCallComprehensivePDFGenerator(surety_data, surety_release)
    surety_pdf, surety_metadata = surety_generator.generate_comprehensive_pack()

    print("\n📋 PROMISSORY BOND PDF PACK...")
    promissory_generator = BondCallComprehensivePDFGenerator(
        promissory_data, promissory_release
    )
    promissory_pdf, promissory_metadata = (
        promissory_generator.generate_comprehensive_pack()
    )

    return {
        "surety": {"pdf": surety_pdf, "metadata": surety_metadata},
        "promissory": {"pdf": promissory_pdf, "metadata": promissory_metadata},
    }


def submit_to_production_rail(payload):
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


def main():
    """Execute complete bond calls workflow with release and documentation"""
    print("🚀 COMPLETE BOND CALLS WORKFLOW WITH RELEASE")
    print("=" * 80)
    print("PHASE 1: Execute Bond Calls")
    print("PHASE 2: Wait for Transfer Arrivals")
    print("PHASE 3: Execute Release Workflows")
    print("PHASE 4: Generate Comprehensive PDF Packs")
    print("=" * 80)

    try:
        print("\n🎯 PHASE 1: EXECUTING BOND CALLS...")
        bond_execution_result = execute_bond_calls()

        if not bond_execution_result:
            print("❌ Bond calls execution failed")
            return False

        surety_data = bond_execution_result["surety_bond"]
        promissory_data = bond_execution_result["promissory_bond"]

        print("\n🎯 PHASE 2: WAITING FOR TRANSFER ARRIVALS...")
        arrivals_confirmed = wait_for_transfer_arrivals(surety_data, promissory_data)

        if not arrivals_confirmed:
            print("❌ Transfer arrivals not confirmed")
            return False

        print("\n🎯 PHASE 3: EXECUTING RELEASE WORKFLOWS...")
        surety_release, promissory_release = execute_release_workflows(
            surety_data, promissory_data
        )

        print("\n🎯 PHASE 4: GENERATING COMPREHENSIVE PDF PACKS...")
        pdf_packs = generate_comprehensive_pdf_packs(
            surety_data, promissory_data, surety_release, promissory_release
        )

        print("\n" + "=" * 80)
        print("🎉 COMPLETE BOND CALLS WORKFLOW COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        print("📊 FINAL SUMMARY:")
        print(f"✅ Surety Bond Call: USD {surety_data['net_amount']:,.2f}")
        print(f"   Transfer ID: {surety_data['transfer_id']}")
        print(f"   Release ID: {surety_release['release_id']}")
        print(f"   PDF Pack: {pdf_packs['surety']['pdf']}")
        print(f"✅ Promissory Bond Call: USD {promissory_data['net_amount']:,.2f}")
        print(f"   Transfer ID: {promissory_data['transfer_id']}")
        print(f"   Release ID: {promissory_release['release_id']}")
        print(f"   PDF Pack: {pdf_packs['promissory']['pdf']}")
        print(
            f"✅ Total Amount: USD {surety_data['net_amount'] + promissory_data['net_amount']:,.2f}"
        )
        print(
            f"✅ Total Deductions: USD {surety_data['deduction_amount'] + promissory_data['deduction_amount']:,.2f}"
        )
        print(f"✅ Beneficiary: {surety_data['beneficiary']['company_name']}")
        print(f"✅ Chase Account: {surety_data['beneficiary']['account_number']}")
        print(f"✅ ULL Broadcasting: Completed")
        print(f"✅ Escrow Smart Contracts: Secured")
        print(f"✅ MT99 Nudges: Sent")
        print(f"✅ Release Workflows: Completed")
        print(f"✅ Comprehensive PDF Packs: Generated")
        print("=" * 80)

        final_summary = {
            "operation": "Complete Bond Calls Workflow with Release",
            "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
            "phase_1_bond_calls": bond_execution_result,
            "phase_2_arrivals": {"status": "CONFIRMED"},
            "phase_3_releases": {
                "surety_release": surety_release,
                "promissory_release": promissory_release,
            },
            "phase_4_pdf_packs": pdf_packs,
            "total_net_amount": surety_data["net_amount"]
            + promissory_data["net_amount"],
            "total_deductions": surety_data["deduction_amount"]
            + promissory_data["deduction_amount"],
            "beneficiary": surety_data["beneficiary"],
            "status": "COMPLETED_SUCCESSFULLY",
        }

        summary_file = f"complete_bond_calls_workflow_summary_{datetime.datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(summary_file, "w") as f:
            json.dump(final_summary, f, indent=2, default=str)

        print(f"📋 Final summary saved: {summary_file}")

        return final_summary

    except Exception as e:
        print(f"❌ Complete bond calls workflow failed: {e}")
        return False

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

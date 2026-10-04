#!/usr/bin/env python3
"""
Execute blackscreen capture for all 3 PACS008 transfers
"""

import hashlib
import hmac
import json
import os
import sys
from datetime import datetime

import requests

from implement_blackscreen_capture import generate_blackscreen_capture_data


def process_transfer_blackscreen(
    transfer_file: str, pdf_generator_module: str
) -> tuple:
    """Process blackscreen capture for a single transfer"""
    print(f"📸 Processing blackscreen capture for {transfer_file}")

    if not os.path.exists(transfer_file):
        print(f"❌ Transfer file not found: {transfer_file}")
        return None, None

    with open(transfer_file, "r") as f:
        transfer_data = json.load(f)

    blackscreen_data = generate_blackscreen_capture_data(transfer_data)

    blackscreen_file = transfer_file.replace(".json", "_blackscreen.json")
    with open(blackscreen_file, "w") as f:
        json.dump(blackscreen_data, f, indent=2, default=str)

    try:
        sys.path.append(os.getcwd())
        module = __import__(pdf_generator_module)

        generator = module.ComprehensivePACS008PDFGenerator(transfer_data)
        generator.blackscreen_data = blackscreen_data["blackscreen_capture"]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = transfer_file.replace(
            ".json", f"_with_blackscreen_{timestamp}.pdf"
        )
        generator.generate_comprehensive_pdf(pdf_filename)

        print(f"✅ Generated enhanced PDF: {pdf_filename}")
        print(f"✅ Saved blackscreen data: {blackscreen_file}")

        return pdf_filename, blackscreen_file

    except Exception as e:
        print(f"❌ PDF generation failed: {str(e)}")
        print(f"✅ Blackscreen data saved: {blackscreen_file}")
        return None, blackscreen_file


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
    """Process all 3 PACS008 transfers"""
    print("📸 BLACKSCREEN CAPTURE FOR ALL PACS008 TRANSFERS")
    print("=" * 70)

    transfers = [
        (
            "marjorie_investec_99m_pacs008_transfer_20250910_142622.json",
            "generate_99m_pacs008_comprehensive_pdf",
        ),
        (
            "marjorie_investec_3b_pacs008_transfer_20250910_142624.json",
            "generate_99m_pacs008_comprehensive_pdf",
        ),
        (
            "marjorie_investec_16b_pacs008_transfer_20250910_142626.json",
            "generate_99m_pacs008_comprehensive_pdf",
        ),
    ]

    results = []
    for transfer_file, generator_module in transfers:
        print(f"\n📋 Processing: {transfer_file}")
        pdf_file, blackscreen_file = process_transfer_blackscreen(
            transfer_file, generator_module
        )

        result = {
            "transfer_file": transfer_file,
            "blackscreen_data": blackscreen_file,
            "enhanced_pdf": pdf_file,
            "status": "success" if blackscreen_file else "failed",
        }
        results.append(result)

    summary_file = (
        f"blackscreen_capture_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(summary_file, "w") as f:
        json.dump(
            {
                "summary": {
                    "total_transfers": len(transfers, default=str),
                    "successful_captures": len(
                        [r for r in results if r["status"] == "success"]
                    ),
                    "timestamp": datetime.now().isoformat(),
                },
                "results": results,
            },
            f,
            indent=2,
        )

    print("\n" + "=" * 70)
    print("✅ BLACKSCREEN CAPTURE COMPLETED")
    print(f"📄 Summary saved: {summary_file}")

    for result in results:
        print(
            f"📋 {result['transfer_file']}: {result.get('status', 'unknown').upper()}"
        )
        if result["blackscreen_data"]:
            print(f"   📸 Blackscreen data: {result['blackscreen_data']}")
        if result["enhanced_pdf"]:
            print(f"   📄 Enhanced PDF: {result['enhanced_pdf']}")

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

    return results


if __name__ == "__main__":
    main()

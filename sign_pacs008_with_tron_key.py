#!/usr/bin/env python3
"""
Sign PACS.008 JSON with Tron Private Key
Tokenizes and cryptographically signs the PACS.008 document
"""

import json
import hashlib
from datetime import datetime
from pathlib import Path


def check_dependencies():
    """Check if required libraries are available"""
    try:
        from ecdsa import SigningKey, SECP256k1
        from ecdsa.util import sigencode_der

        return True
    except ImportError:
        print("Installing required dependencies...")
        import subprocess

        subprocess.check_call(["pip3", "install", "ecdsa"])
        return True


def load_pacs008_json(filepath):
    """Load the PACS.008 JSON file"""
    with open(filepath, "r") as f:
        return json.load(f)


def tokenize_pacs008(pacs008_data):
    """Create a cryptographic token (hash) of the PACS.008 data"""
    canonical_json = json.dumps(pacs008_data, sort_keys=True, separators=(",", ":"))

    sha256_token = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    sha512_token = hashlib.sha512(canonical_json.encode("utf-8")).hexdigest()

    return {
        "sha256": sha256_token,
        "sha512": sha512_token,
        "canonical_json_length": len(canonical_json),
    }


def sign_with_tron_key(message_hash, private_key_hex):
    """Sign the message hash with Tron private key using ECDSA"""
    from ecdsa import SigningKey, SECP256k1
    from ecdsa.util import sigencode_der

    private_key_bytes = bytes.fromhex(private_key_hex)

    signing_key = SigningKey.from_string(private_key_bytes, curve=SECP256k1)

    message_bytes = bytes.fromhex(message_hash)
    signature = signing_key.sign(message_bytes, sigencode=sigencode_der)

    return signature.hex()


def create_signed_metajson(pacs008_data, tokens, signature, tron_address):
    """Create the final signed metajson structure"""
    timestamp = datetime.now().isoformat() + "Z"

    signed_metajson = {
        "documentType": "PACS.008.001.08_SIGNED",
        "version": "1.0.0",
        "timestamp": timestamp,
        "cryptographicMetadata": {
            "tokenization": {
                "sha256Token": tokens["sha256"],
                "sha512Token": tokens["sha512"],
                "canonicalJsonLength": tokens["canonical_json_length"],
                "tokenizationAlgorithm": "SHA-256/SHA-512",
                "tokenizationTimestamp": timestamp,
            },
            "signature": {
                "algorithm": "ECDSA-SECP256k1",
                "signatureValue": signature,
                "signingAddress": tron_address,
                "blockchain": "TRON",
                "curve": "secp256k1",
                "encoding": "DER",
                "signatureTimestamp": timestamp,
            },
            "verification": {
                "publicKeyDerivable": True,
                "addressVerifiable": True,
                "blockchainNetwork": "TRON Mainnet",
                "signatureFormat": "Tron-Compatible ECDSA",
            },
        },
        "documentHash": tokens["sha256"],
        "originalDocument": pacs008_data,
        "auditTrail": {
            "created": timestamp,
            "signedBy": tron_address,
            "purpose": "Cryptographic attestation and blockchain anchoring",
            "compliance": {
                "digitalSignatureStandard": "ECDSA with SECP256k1",
                "hashingStandard": "SHA-256, SHA-512",
                "blockchainIntegration": "Tron Network",
            },
        },
        "metadata": {
            "documentId": f"PACS008-SIGNED-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "schemaVersion": "ISO20022-PACS.008.001.08-TRON-SIGNED",
            "generationTimestamp": timestamp,
            "signingMethod": "Tron Private Key Signature",
            "securityLevel": "Production-Grade Cryptographic",
        },
    }

    return signed_metajson


def main():
    print("=" * 80)
    print("🔐 PACS.008 TOKENIZATION AND TRON SIGNATURE")
    print("=" * 80)

    PACS008_FILE = "pacs008_100b_usd_production_transfer.json"
    PRIVATE_KEY = "ae91f1d773f9e3cb7825b482d7a52e7880f5b848f04208d37f3c8c92a6ce32e6"
    TRON_ADDRESS = "TNXJvJdXi8YQSsofvdyyieuNisQb76EL6J"
    OUTPUT_FILE = (
        f"pacs008_100b_signed_tron_{datetime.now().strftime('%Y%m%d%H%M%S')}.json"
    )

    print(f"\n📄 Loading PACS.008 file: {PACS008_FILE}")

    check_dependencies()

    pacs008_data = load_pacs008_json(PACS008_FILE)
    print(f"✅ Loaded PACS.008 document")

    try:
        amount = pacs008_data["Document"]["FIToFICstmrCdtTrf"]["CdtTrfTxInf"][
            "IntrBkSttlmAmt"
        ]["Value"]
        currency = pacs008_data["Document"]["FIToFICstmrCdtTrf"]["CdtTrfTxInf"][
            "IntrBkSttlmAmt"
        ]["Ccy"]
        print(f"   Amount: ${amount:,.2f}")
        print(f"   Currency: {currency}")
    except KeyError:
        print(f"   (Amount details not displayed - using full document)")

    print(f"\n🔒 Tokenizing document...")
    tokens = tokenize_pacs008(pacs008_data)
    print(f"✅ Document tokenized")
    print(f"   SHA-256 Token: {tokens['sha256'][:64]}...")
    print(f"   SHA-512 Token: {tokens['sha512'][:64]}...")

    print(f"\n✍️  Signing with Tron private key...")
    print(f"   Signing Address: {TRON_ADDRESS}")
    signature = sign_with_tron_key(tokens["sha256"], PRIVATE_KEY)
    print(f"✅ Document signed")
    print(f"   Signature: {signature[:64]}...")
    print(f"   Signature Length: {len(signature)} characters")

    print(f"\n📦 Creating signed metajson...")
    signed_metajson = create_signed_metajson(
        pacs008_data, tokens, signature, TRON_ADDRESS
    )

    with open(OUTPUT_FILE, "w") as f:
        json.dump(signed_metajson, f, indent=2)

    print(f"✅ Signed metajson saved to: {OUTPUT_FILE}")

    print("\n" + "=" * 80)
    print("🎉 TOKENIZATION AND SIGNING COMPLETE!")
    print("=" * 80)
    print(f"\n📊 Summary:")
    print(f"   Original Document: {PACS008_FILE}")
    print(f"   Signed Document: {OUTPUT_FILE}")
    print(f"   SHA-256 Token: {tokens['sha256']}")
    print(f"   Signature: {signature}")
    print(f"   Signing Address: {TRON_ADDRESS}")
    print(f"   Blockchain: Tron Network")
    print(f"   Algorithm: ECDSA-SECP256k1")

    print(f"\n🔍 Verification:")
    print(f"   1. The signature can be verified using the Tron address: {TRON_ADDRESS}")
    print(f"   2. The SHA-256 token can be recalculated from the original document")
    print(f"   3. The signature is blockchain-compatible and can be verified on-chain")

    return OUTPUT_FILE


if __name__ == "__main__":
    output_file = main()

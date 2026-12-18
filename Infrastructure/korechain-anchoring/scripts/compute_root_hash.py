#!/usr/bin/env python3
"""
KoreNet Signing Pack Root Hash Computation Script

This script computes the root hash for the KoreNet Signing Pack governance documents
by following the anchoring specification:
1. Verify SHA-256 hashes of each document against the spec
2. Sort documents by file_name ascending
3. Concatenate raw hash bytes in order
4. Compute SHA-256 of the concatenation to produce rootHash

Usage:
    python compute_root_hash.py --spec <anchor_spec.json> --documents-dir <path>
    python compute_root_hash.py --help
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple


def compute_sha256(file_path: str) -> str:
    """Compute SHA-256 hash of a file and return as hex string."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()


def load_anchor_spec(spec_path: str) -> Dict:
    """Load and parse the anchor specification JSON file."""
    with open(spec_path, "r") as f:
        return json.load(f)


def verify_document_hashes(
    spec: Dict, documents_dir: str
) -> Tuple[bool, List[Dict], List[Dict]]:
    """
    Verify SHA-256 hashes of documents against the specification.
    
    Returns:
        Tuple of (all_match, matched_docs, mismatched_docs)
    """
    matched = []
    mismatched = []
    missing = []
    
    for doc in spec["documents"]:
        file_name = doc["file_name"]
        expected_hash = doc["sha256"]
        file_path = os.path.join(documents_dir, file_name)
        
        if not os.path.exists(file_path):
            missing.append({
                "file_name": file_name,
                "expected_hash": expected_hash,
                "status": "MISSING",
                "error": f"File not found: {file_path}"
            })
            continue
        
        actual_hash = compute_sha256(file_path)
        
        if actual_hash == expected_hash:
            matched.append({
                "file_name": file_name,
                "sha256": actual_hash,
                "status": "VERIFIED"
            })
        else:
            mismatched.append({
                "file_name": file_name,
                "expected_hash": expected_hash,
                "actual_hash": actual_hash,
                "status": "MISMATCH"
            })
    
    all_match = len(mismatched) == 0 and len(missing) == 0
    return all_match, matched, mismatched + missing


def compute_root_hash(spec: Dict) -> str:
    """
    Compute the root hash from the anchor specification.
    
    Algorithm:
    1. Sort documents by file_name ascending
    2. Convert each sha256 hex string to raw bytes
    3. Concatenate all raw bytes in order
    4. Compute SHA-256 of the concatenation
    
    Returns:
        Root hash as hex string (without 0x prefix)
    """
    # Sort documents by file_name
    sorted_docs = sorted(spec["documents"], key=lambda d: d["file_name"])
    
    # Concatenate raw hash bytes
    concatenated = b""
    for doc in sorted_docs:
        hash_bytes = bytes.fromhex(doc["sha256"])
        concatenated += hash_bytes
    
    # Compute SHA-256 of concatenation
    root_hash = hashlib.sha256(concatenated).hexdigest()
    return root_hash


def compute_root_hash_from_files(documents_dir: str, file_names: List[str]) -> str:
    """
    Compute root hash directly from document files.
    
    This is useful for verification when you have the actual files
    but not necessarily the spec.
    """
    # Sort file names
    sorted_names = sorted(file_names)
    
    # Compute hashes and concatenate
    concatenated = b""
    for file_name in sorted_names:
        file_path = os.path.join(documents_dir, file_name)
        hash_hex = compute_sha256(file_path)
        hash_bytes = bytes.fromhex(hash_hex)
        concatenated += hash_bytes
    
    # Compute SHA-256 of concatenation
    root_hash = hashlib.sha256(concatenated).hexdigest()
    return root_hash


def main():
    parser = argparse.ArgumentParser(
        description="Compute root hash for KoreNet Signing Pack anchoring"
    )
    parser.add_argument(
        "--spec",
        type=str,
        default="config/KoreNet_SigningPack_KoreChain_AnchorSpec.json",
        help="Path to anchor specification JSON file"
    )
    parser.add_argument(
        "--documents-dir",
        type=str,
        default="documents",
        help="Directory containing the PDF documents"
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify hashes, don't compute root hash"
    )
    parser.add_argument(
        "--output-json",
        type=str,
        help="Output results to JSON file"
    )
    
    args = parser.parse_args()
    
    # Resolve paths relative to script location if not absolute
    script_dir = Path(__file__).parent.parent
    spec_path = args.spec if os.path.isabs(args.spec) else script_dir / args.spec
    docs_dir = args.documents_dir if os.path.isabs(args.documents_dir) else script_dir / args.documents_dir
    
    print("=" * 60)
    print("KoreNet Signing Pack Root Hash Computation")
    print("=" * 60)
    print(f"\nSpec file: {spec_path}")
    print(f"Documents directory: {docs_dir}")
    
    # Load specification
    try:
        spec = load_anchor_spec(str(spec_path))
    except FileNotFoundError:
        print(f"\nERROR: Specification file not found: {spec_path}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"\nERROR: Invalid JSON in specification file: {e}")
        sys.exit(1)
    
    print(f"\nAnchor Set: {spec.get('anchor_set', 'Unknown')}")
    print(f"Generated: {spec.get('generated_utc', 'Unknown')}")
    print(f"Documents in spec: {len(spec['documents'])}")
    
    # Verify document hashes
    print("\n" + "-" * 60)
    print("Document Hash Verification")
    print("-" * 60)
    
    all_match, matched, mismatched = verify_document_hashes(spec, str(docs_dir))
    
    for doc in matched:
        print(f"\n[VERIFIED] {doc['file_name']}")
        print(f"  SHA-256: {doc['sha256']}")
    
    for doc in mismatched:
        status = doc.get("status", "MISMATCH")
        print(f"\n[{status}] {doc['file_name']}")
        if "error" in doc:
            print(f"  Error: {doc['error']}")
        else:
            print(f"  Expected: {doc['expected_hash']}")
            print(f"  Actual:   {doc['actual_hash']}")
    
    if not all_match:
        print("\n" + "=" * 60)
        print("ERROR: Hash verification failed!")
        print("Some documents are missing or have mismatched hashes.")
        print("Please ensure all documents match the specification.")
        print("=" * 60)
        
        if args.verify_only:
            sys.exit(1)
        else:
            print("\nWARNING: Proceeding with root hash computation using spec hashes...")
    
    if args.verify_only:
        print("\n" + "=" * 60)
        print("Verification complete. All hashes match!")
        print("=" * 60)
        sys.exit(0)
    
    # Compute root hash
    print("\n" + "-" * 60)
    print("Root Hash Computation")
    print("-" * 60)
    
    root_hash = compute_root_hash(spec)
    
    print("\nSorted document order:")
    sorted_docs = sorted(spec["documents"], key=lambda d: d["file_name"])
    for i, doc in enumerate(sorted_docs, 1):
        print(f"  {i}. {doc['file_name']}")
        print(f"     {doc['sha256']}")
    
    print(f"\nRoot Hash (hex): {root_hash}")
    print(f"Root Hash (0x):  0x{root_hash}")
    print(f"Root Hash (bytes32): 0x{root_hash}")
    
    # Output results
    result = {
        "anchor_set": spec.get("anchor_set"),
        "generated_utc": spec.get("generated_utc"),
        "reference_id": spec.get("anchoring_model", {}).get("reference_id", "KORENET_SIGNING_PACK_TOTALITY"),
        "documents": sorted_docs,
        "root_hash": root_hash,
        "root_hash_0x": f"0x{root_hash}",
        "verification": {
            "all_match": all_match,
            "verified_count": len(matched),
            "mismatch_count": len(mismatched)
        }
    }
    
    if args.output_json:
        output_path = args.output_json if os.path.isabs(args.output_json) else script_dir / args.output_json
        with open(output_path, "w") as f:
            json.dump(result, f, indent=2)
        print(f"\nResults written to: {output_path}")
    
    print("\n" + "=" * 60)
    print("Root hash computation complete!")
    print("=" * 60)
    print(f"\nUse this root hash for anchoring:")
    print(f"  anchorDocumentSet(0x{root_hash}, \"KORENET_SIGNING_PACK_TOTALITY\", \"<metaJsonCid>\")")
    
    return root_hash


if __name__ == "__main__":
    main()

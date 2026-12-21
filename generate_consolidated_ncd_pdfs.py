#!/usr/bin/env python3
"""
KoreNet Consolidated NCD PDF Generator

Combines all 4 document types (ISIN Registration, Clearstream Registration,
Ownership Certificate, Fund Location Instructions) into a single consolidated
PDF per NCD.
"""

import os
from pypdf import PdfWriter as PdfMerger
import json
from datetime import datetime, timezone

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys as _cg_sys  # noqa: E402

_cg_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)


def merge_pdfs(pdf_files: list, output_path: str) -> str:
    """Merge multiple PDFs into a single file."""
    merger = PdfMerger()
    
    for pdf_file in pdf_files:
        if os.path.exists(pdf_file):
            merger.append(pdf_file)
            print(f"    Added: {os.path.basename(pdf_file)}")
        else:
            print(f"    WARNING: File not found: {pdf_file}")
    
    merger.write(output_path)
    merger.close()
    
    return output_path


def main():
    """Main function to generate consolidated NCD PDFs."""
    print("=" * 80)
    print("KoreNet Consolidated NCD PDF Generator")
    print("=" * 80)
    print()
    
    # Directories
    source_dir = "/home/ubuntu/repos/KoreNet/ncd_comprehensive_documentation"
    output_dir = "/home/ubuntu/repos/KoreNet/ncd_consolidated_packs"
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # NCD configurations
    ncds = [
        {
            "company": "korechain.cloud",
            "slug": "korechain_io",
            "isin": "KYA7A49F6703",
            "principal": "USD 500,000,000"
        },
        {
            "company": "KoreConX",
            "slug": "koreconx",
            "isin": "US1E83F97EB9",
            "principal": "USD 500,000,000"
        },
        {
            "company": "KoreLynx",
            "slug": "korelynx",
            "isin": "GB85D31A0714",
            "principal": "USD 500,000,000"
        },
        {
            "company": "Kore.ai",
            "slug": "kore_ai",
            "isin": "USE6E5C02445",
            "principal": "USD 2,500,000,000"
        }
    ]
    
    # Document types in order
    doc_types = [
        ("isin_registration_certificate", "ISIN Registration Certificate"),
        ("clearstream_registration", "Clearstream Registration"),
        ("ownership_certificate", "Ownership Certificate"),
        ("fund_location_instructions", "Fund Location Instructions")
    ]
    
    consolidated_files = []
    
    for ncd in ncds:
        # Fail-closed: refuse to package a Clearstream registration into the
        # consolidated pack without a verifiable EXTERNAL confirmation
        # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
        require_verified_custody_registration("CLEARSTREAM", ncd["isin"])
        print(f"Processing: {ncd['company']} (ISIN: {ncd['isin']})")
        print(f"  Principal: {ncd['principal']}")
        
        # Build list of PDFs to merge
        pdf_files = []
        for doc_suffix, doc_name in doc_types:
            pdf_path = os.path.join(source_dir, f"{ncd['slug']}_{doc_suffix}.pdf")
            pdf_files.append(pdf_path)
        
        # Output filename
        output_filename = f"{ncd['slug']}_complete_ncd_pack.pdf"
        output_path = os.path.join(output_dir, output_filename)
        
        # Merge PDFs
        print("  Merging documents:")
        merge_pdfs(pdf_files, output_path)
        
        file_size = os.path.getsize(output_path)
        print(f"  Output: {output_filename} ({file_size:,} bytes)")
        print()
        
        consolidated_files.append({
            "company": ncd['company'],
            "isin": ncd['isin'],
            "principal": ncd['principal'],
            "filename": output_filename,
            "path": output_path,
            "size_bytes": file_size
        })
    
    # Save manifest
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_ncds": len(ncds),
        "total_principal": "USD 4,000,000,000",
        "consolidated_packs": consolidated_files
    }
    
    manifest_path = os.path.join(output_dir, "consolidated_manifest.json")
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print("=" * 80)
    print("CONSOLIDATION COMPLETE")
    print("=" * 80)
    print()
    print(f"Output Directory: {output_dir}")
    print(f"Total Consolidated PDFs: {len(consolidated_files)}")
    print()
    print("Consolidated NCD Packs:")
    for cf in consolidated_files:
        print(f"  - {cf['company']} ({cf['isin']}): {cf['filename']}")
    
    return manifest


if __name__ == "__main__":
    main()

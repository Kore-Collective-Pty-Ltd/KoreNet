#!/bin/bash
set -euo pipefail


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="${SCRIPT_DIR}/packages"

echo "=========================================="
echo "KoreNet Welcome Pack Packaging"
echo "=========================================="

mkdir -p "${OUTPUT_DIR}"

BANKS=("sarb" "capitec" "standard-bank" "fnb" "nedbank" "absa" "investec" "bank-of-uganda" "stanbic-bank-uganda")

for bank in "${BANKS[@]}"; do
    echo ""
    echo "Packaging ${bank} welcome pack..."
    
    PACK_DIR="${SCRIPT_DIR}/${bank}"
    ZIP_FILE="${OUTPUT_DIR}/korenet-${bank}-welcome-pack-v7.7.7.zip"
    
    if [ ! -d "${PACK_DIR}" ]; then
        echo "⚠️  ${bank} directory not found, skipping..."
        continue
    fi
    
    cd "${SCRIPT_DIR}"
    zip -r "${ZIP_FILE}" "${bank}" -x "*.git*" -x "*node_modules*" -x "*.DS_Store" > /dev/null 2>&1
    
    if [ -f "${ZIP_FILE}" ]; then
        SIZE=$(du -h "${ZIP_FILE}" | cut -f1)
        echo "✅ ${bank} packaged successfully (${SIZE})"
    else
        echo "❌ Failed to package ${bank}"
    fi
done

echo ""
echo "=========================================="
echo "Packaging Complete"
echo "=========================================="
echo "Output directory: ${OUTPUT_DIR}"
echo "Total packages: $(ls -1 ${OUTPUT_DIR}/*.zip 2>/dev/null | wc -l)"
echo ""
echo "Package contents:"
ls -lh "${OUTPUT_DIR}"/*.zip 2>/dev/null || echo "No packages created"
echo "=========================================="

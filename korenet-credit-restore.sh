#!/bin/bash
set -e

echo "[KoreNet] All-in-One Credit & Compliance Restoration"
echo "=================================================="

if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed."
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_SCRIPT="./korenet-cli.py"

if [ ! -f "$CLI_SCRIPT" ]; then
    echo "Error: korenet-cli.py not found at $CLI_SCRIPT"
    exit 1
fi

chmod +x "$CLI_SCRIPT"

echo "[0/7] Checking dependencies..."
python3 -c "import requests, jwt" 2>/dev/null || {
    echo "Installing required Python packages..."
    pip3 install -q requests pyjwt
}

echo ""
python3 "$CLI_SCRIPT" workflow \
    --threshold 1000 \
    --invoice "FZX05TJI-0275" \
    --credit-amount 5000

if [ $? -eq 0 ]; then
    echo ""
    echo "[✅] KoreNet restoration completed successfully!"
    exit 0
else
    echo ""
    echo "[❌] KoreNet restoration encountered errors. Check logs for details."
    exit 1
fi

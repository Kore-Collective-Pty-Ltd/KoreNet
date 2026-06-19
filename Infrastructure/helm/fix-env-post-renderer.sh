#!/bin/bash
# Helm post-renderer wrapper that fixes env var corruption from umbrella chart coalescing.
# Usage: helm upgrade --post-renderer=./fix-env-post-renderer.sh
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "${SCRIPT_DIR}/fix-env-post-renderer.py"

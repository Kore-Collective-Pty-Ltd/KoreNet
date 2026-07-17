#!/usr/bin/env bash
# Same as apply-godaddy-tls-aks.sh — apply trusted GoDaddy cert (no GitHub Actions required).
exec "$(dirname "$0")/apply-godaddy-tls-aks.sh" "$@"

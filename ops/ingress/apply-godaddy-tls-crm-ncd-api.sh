#!/usr/bin/env bash
# Same as apply-godaddy-tls-aks.sh \x97 apply trusted GoDaddy cert (no GitHub Actions required).
exec "$(dirname "$0")/apply-godaddy-tls-aks.sh" "$@"

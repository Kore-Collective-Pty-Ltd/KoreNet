#!/usr/bin/env bash
# Validate a six-bank observer rollout locally. Live deployment is available
# only through RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001 in runbook-executor.

set -euo pipefail

if [[ "$#" -ne 4 ]]; then
    echo "Usage: $0 <edge-image@sha256:digest> <bank-image@sha256:digest> <servicebus-fqdn> <bindings.json>" >&2
    exit 64
fi

IMAGE="$1"
BANK_SERVER_IMAGE="$2"
SERVICE_BUS_FQDN="$3"
BINDINGS_FILE="$4"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
RUNBOOK_ID="RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001"

if [[ ! -f "$BINDINGS_FILE" ]]; then
    echo "Bindings file not found: $BINDINGS_FILE" >&2
    exit 66
fi

command -v python3 >/dev/null 2>&1 || {
    echo "python3 is required" >&2
    exit 69
}
command -v helm >/dev/null 2>&1 || {
    echo "helm is required" >&2
    exit 69
}

PARAMETERS="$(python3 - "$IMAGE" "$BANK_SERVER_IMAGE" "$SERVICE_BUS_FQDN" "$BINDINGS_FILE" <<'PY'
import json
import pathlib
import sys

image = sys.argv[1]
bank_server_image = sys.argv[2]
service_bus_fqdn = sys.argv[3]
bindings = json.loads(pathlib.Path(sys.argv[4]).read_text(encoding="utf-8"))
print(json.dumps({
    "image": image,
    "bankServerImage": bank_server_image,
    "serviceBusNamespaceFqdn": service_bus_fqdn,
    "bindings": bindings,
    "execute": False,
    "executionIntentObject": {
        "intent": "validate-six-bank-shadow-observer-rollout",
        "movesMoney": False,
    },
}, separators=(",", ":")))
PY
)"

export REPO_ROOT
export KORENET_RUNBOOK_ID="$RUNBOOK_ID"
export KORENET_CONFIRMATION_PHRASE="CONFIRM RUNBOOK EXECUTION: $RUNBOOK_ID"
export KORENET_CORRELATION_ID="local-validation-$(date -u +%Y%m%dT%H%M%SZ)"
export KORENET_RUNBOOK_PARAMETERS="$PARAMETERS"

python3 "${REPO_ROOT}/Scripts/rb_sa_bank_edge_observers_rollout_001.py"

echo "Validation completed. No Kubernetes state was changed."
echo "Live execution requires a signed approval envelope, PNR preflight, execution intent,"
echo "and the exact human confirmation phrase through runbook-executor."

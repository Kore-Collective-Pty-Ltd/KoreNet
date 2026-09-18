"""Generate validated parameter files; never sign, approve or execute a runbook."""

import argparse
import hashlib
import json
from pathlib import Path

from rb_matilda_onboarding_001 import FIXED_TENANT, PACK_RUNBOOK, PACK_SHA256, TENANT_RUNBOOK, validate_parameters


def build_parameters(runbook_id: str, execute: bool, tenant_id: str | None = None, storage_account: str | None = None) -> dict:
    action = "PROVISION_TENANT_RECORD" if runbook_id == TENANT_RUNBOOK else "PUBLISH_PRIVATE_WELCOME_PACK"
    payload = {**FIXED_TENANT, "environment": "production", "execute": execute,
               "executionIntentObject": {"runbookId": runbook_id, "requestedAction": action}}
    if runbook_id == PACK_RUNBOOK:
        payload.update(tenantId=tenant_id, packSha256=PACK_SHA256, storageAccount=storage_account,
                       container="matilda-onboarding")
    return validate_parameters(runbook_id, payload)


def generate(output: Path, tenant_id: str | None = None, storage_account: str | None = None) -> list[dict]:
    if bool(tenant_id) != bool(storage_account):
        raise ValueError("Supply both verified tenant ID and approved storage account, or neither")
    operations = [(TENANT_RUNBOOK, "tenant")]
    if tenant_id and storage_account:
        operations.append((PACK_RUNBOOK, "welcome"))
    prepared = []
    for runbook_id, label in operations:
        for execute in (False, True):
            payload = build_parameters(runbook_id, execute, tenant_id, storage_account)
            name = f"{label}.{'execute' if execute else 'dry-run'}.parameters.json"
            data = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
            prepared.append((name, data, runbook_id))
    if output.exists():
        raise ValueError("Output directory already exists; choose a new directory to preserve reviewed payloads")
    output.mkdir(parents=True)
    inventory = []
    for name, data, runbook_id in prepared:
        (output / name).write_bytes(data)
        inventory.append({"file": name, "runbookId": runbook_id, "fileSha256": hashlib.sha256(data).hexdigest()})
    (output / "handoff.json").write_text(json.dumps({
        "status": "PARAMETERS_ONLY_NOT_APPROVED", "parameters": inventory,
        "packPublicationPrepared": bool(tenant_id and storage_account),
        "remainingPublicationInputs": [] if tenant_id and storage_account else ["verifiedTenantId", "approvedStorageAccount"],
        "approval": "Each invocation needs its own fresh signed envelope over the exact parameter object, plus the operator confirmation phrase.",
        "hashMeaning": "fileSha256 is a file integrity hash, not the executor approval parametersSha256.",
        "execution": "Invoke registered runbooks through the executor only; never run the handler directly.",
    }, indent=2) + "\n", encoding="utf-8")
    return inventory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--tenant-id")
    parser.add_argument("--storage-account")
    args = parser.parse_args()
    print(json.dumps(generate(args.out_dir, args.tenant_id, args.storage_account), indent=2))
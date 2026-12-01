"""Install the reviewed Prime SQLSTATE image through the approved executor."""

from __future__ import annotations

import copy
import json
import os
import re
import uuid
from datetime import datetime, timezone

from rb_gadget_audit_backends_repair_001 import (
    BackendRepairError,
    admission_preview,
    commit_allowed,
    image_index,
    kube,
    patch_operations,
    resource,
)
from rb_gadget_portal_rollout_001 import fingerprint, unmanaged

RUNBOOK_ID = "RB-PRIME-SQL-DIAGNOSTICS-001"
IMAGE = (
    "korenetsacr.azurecr.io/korenet-prime@sha256:"
    "cc01303d6d6700621b385877cd2d2b050fe810bceb4914dcffd918c84221a7d0"
)


def install(parameters):
    if not isinstance(parameters, dict) or set(parameters) != {
        "image",
        "expectedDeploymentUid",
        "expectedSpecSha256",
        "execute",
        "executionIntentObject",
    }:
        raise BackendRepairError("Exact diagnostic parameters required")
    if parameters["image"] != IMAGE or type(parameters["execute"]) is not bool:
        raise BackendRepairError(
            "Reviewed diagnostic image and boolean execute required"
        )
    if (
        not isinstance(parameters["expectedSpecSha256"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", parameters["expectedSpecSha256"])
        or parameters["executionIntentObject"]
        != {
            "runbookId": RUNBOOK_ID,
            "requestedAction": "INSTALL_PRIME_SQLSTATE_DIAGNOSTICS",
            "movesMoney": False,
            "setsCustomerVisible": False,
        }
        or any(
            type(parameters["executionIntentObject"].get(key)) is not bool
            for key in ("movesMoney", "setsCustomerVisible")
        )
    ):
        raise BackendRepairError("Diagnostic intent or baseline fingerprint invalid")
    current = resource("deployment", "korenet-prime")
    unmanaged(current)
    if (
        current["metadata"]["uid"] != parameters["expectedDeploymentUid"]
        or fingerprint(current["spec"]) != parameters["expectedSpecSha256"]
    ):
        raise BackendRepairError("Signed Prime baseline changed")
    desired = copy.deepcopy(current)
    desired["spec"]["template"]["spec"]["containers"][
        image_index(desired, "korenet-prime")
    ]["image"] = IMAGE
    desired = admission_preview(current, desired)
    if not parameters["execute"]:
        return {
            "status": "DRY_RUN_VALIDATED",
            "imageChanged": False,
            "serviceHealed": False,
        }
    commit_allowed()
    kube(
        "patch",
        "deployment",
        "korenet-prime",
        "-n",
        "default",
        "--type=json",
        "-p",
        json.dumps(patch_operations(current, desired)),
    )
    actual = resource("deployment", "korenet-prime")
    if (
        actual["metadata"]["uid"] != current["metadata"]["uid"]
        or actual["spec"] != desired["spec"]
    ):
        raise BackendRepairError("Prime diagnostic image installation not verified")
    return {
        "status": "COMPLETED",
        "imageChanged": True,
        "operationCompleted": "DIAGNOSTIC_IMAGE_SPEC_INSTALLED",
        "serviceHealed": False,
        "readinessVerified": False,
        "diagnosisStillRequired": True,
        "generation": actual["metadata"]["generation"],
        "noAutomaticRollback": True,
    }


def main():
    cid = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(cid)
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
            or os.environ.get("RUNBOOK_ENABLE_PRIME_SQL_DIAGNOSTICS") != "true"
        ):
            raise BackendRepairError(
                "Exact enabled diagnostic runbook confirmation required"
            )
        result = install(json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")))
    except Exception as error:
        result = {
            "status": "FAILED",
            "reasonType": type(error).__name__,
            "reason": (
                str(error)
                if isinstance(error, BackendRepairError)
                else "Diagnostic installation failed; reconcile current deployment"
            ),
            "serviceHealed": False,
        }
    print(
        json.dumps(
            {
                "eventType": "prime.sql.diagnostics.installation",
                "source": RUNBOOK_ID,
                "correlationId": cid,
                "causationId": cid,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "HIGH",
                "topic": "korenet-infrastructure-errors",
                **result,
            }
        ),
        flush=True,
    )
    return 0 if result["status"] in ("COMPLETED", "DRY_RUN_VALIDATED") else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Bounded release assessment in the existing fenced engineering worker."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from koreone_release_assurance import assess


def assess_release(ctx: Any) -> dict:
    payload = ctx.item["payload"]
    if not isinstance(payload, dict) or set(payload) != {"profile", "bundle"}:
        raise ValueError("Release work requires only profile and evidence bundle")
    if type(ctx.store).__name__ != "MssqlStore":
        raise ValueError("Release continuity requires the existing durable MSSQL store")
    bundle = payload["bundle"]
    if (
        not isinstance(bundle, dict)
        or bundle.get("correlationId") != ctx.item["correlationId"]
    ):
        raise ValueError("Release evidence correlation differs from the work item")
    digest = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    previous = ctx.resume_state()
    if previous.get("releaseInputSha256") not in (None, digest):
        raise ValueError(
            "Resumed release work has different evidence; create a new work item"
        )
    ctx.heartbeat()
    report = assess(bundle, payload["profile"])
    # The checkpoint persists the assessment, not a self-issued mission or
    # certification receipt. Fencing remains enforced by the kernel.
    ctx.checkpoint(
        {
            "releaseInputSha256": digest,
            "releaseAssessment": report,
            "stage": "EVIDENCE_ASSESSED",
        }
    )
    ctx.publish(
        "omegaprime.release.assessment",
        {
            "assessmentId": report["assessmentId"],
            "profile": report["profile"],
            "status": report["status"],
            "certificateIssued": False,
            "authorizesDeployment": False,
            "inputSha256": digest,
        },
        severity="LOW" if report["status"] == "PASS" else "HIGH",
    )
    return {
        "assessment": report,
        "evidenceComplete": report["status"] == "PASS",
        "checkpointBackend": "MSSQL",
        "authorizesDeployment": False,
        "certificateIssued": False,
    }

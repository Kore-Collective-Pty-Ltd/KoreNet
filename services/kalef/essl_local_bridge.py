"""Isolated, offline-only ESSL/ALIE/RCE neutral feedback adapter.

This is deliberately not a production HTTP endpoint or MCP grant. It uses
the canonical K-ALEF registry and feedback pipeline, with an isolated
MemoryStore and a local event collector (no Azure, SQL or network). The
calling durable local review journal records the result; the instance is
ephemeral. No outcome, candidate promotion or financial action is invoked.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys

import models
import registry
import store
from feedback import FeedbackPipeline

MAX_INPUT = 131072


def _digest(value):
    canonical = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


class LocalEvents:
    def __init__(self):
        self.events = []

    def emit(self, event_type, correlation_id, payload, **kwargs):
        self.events.append(event_type)


def record_neutral_review(data):
    if not isinstance(data, dict) or set(data) != {"receipt", "reviewer"}:
        raise ValueError("invalid local review envelope")
    actor = data["reviewer"]
    if not isinstance(actor, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}", actor
    ):
        raise ValueError("invalid local reviewer")
    receipt = data["receipt"]
    if not isinstance(receipt, dict):
        raise ValueError("invalid receipt")
    expected_keys = {
        "schema",
        "classification",
        "scope",
        "engine",
        "runId",
        "scenarioVersion",
        "hypothesisRef",
        "datasetDigest",
        "baseline",
        "candidate",
        "inputDigest",
        "decision",
        "metrics",
        "independentlyVerified",
        "holdoutIndependenceVerified",
        "externalSubmissionAllowed",
        "productionPromotionAllowed",
        "status",
        "receiptDigest",
        "kalefReviewDraft",
    }
    if set(receipt) != expected_keys:
        raise ValueError("unexpected or missing receipt fields")
    if (
        receipt["schema"] != "essl/kalef-evaluation-receipt/v1"
        or receipt["classification"] != "SIMULATED"
        or receipt["status"] != "SIMULATION_REVIEW_ONLY"
        or receipt["engine"] not in ("ESSL", "ALIE", "RCE")
        or receipt["decision"]
        not in ("REGRESSION", "CANDIDATE_IMPROVEMENT", "NO_MATERIAL_CHANGE")
        or any(
            receipt[field] is not False
            for field in (
                "independentlyVerified",
                "holdoutIndependenceVerified",
                "externalSubmissionAllowed",
                "productionPromotionAllowed",
            )
        )
    ):
        raise ValueError("not a simulation-only neutral review")
    scope = receipt["scope"]
    if (
        not isinstance(scope, dict)
        or set(scope) != {"profile", "tenantId", "compartmentId"}
        or scope["profile"] not in ("standalone", "saas", "sovereign", "hybrid")
        or not all(
            isinstance(scope[key], str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}", scope[key])
            for key in ("tenantId", "compartmentId")
        )
    ):
        raise ValueError("invalid local scope")
    digest = _digest(
        {
            k: v
            for k, v in receipt.items()
            if k not in ("receiptDigest", "kalefReviewDraft")
        }
    )
    if receipt["receiptDigest"] != digest:
        raise ValueError("receipt digest mismatch")
    run = receipt["runId"]
    if not isinstance(run, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}", run
    ):
        raise ValueError("invalid run identifier")
    expected = {
        "channel": "telemetry",
        "sentiment": "REQUIRES_REVIEW",
        "outcomeClass": None,
        "subjectRef": "simulation:" + run,
        "detail": (
            "SIMULATED local benchmark: " + receipt["decision"] + "; review required"
        ),
        "evidenceRefs": [digest],
        "idempotencyKey": digest,
    }
    if receipt["kalefReviewDraft"] != expected:
        raise ValueError("only canonical neutral review draft is accepted")
    # A new synthetic, local-only registry per invocation. No live agent
    # identity is reused or registered in the production K-ALEF service.
    memory = store.MemoryStore()
    publisher = LocalEvents()
    reg = registry.AgentRegistry(memory, publisher)
    agent = "local-simulation-" + _digest(scope)[7:31]
    reg.register(
        models.AgentRegisterRequest(
            agentId=agent,
            agentName=agent,
            agentRole="local-synthetic-review",
            agentOwner="isolated-lab",
            actor="local-bridge",
            domains=["engineering"],
            tenantId=scope["tenantId"],
        )
    )
    reg.activate(agent, "local-bridge")
    pipe = FeedbackPipeline(memory, publisher)
    request = models.FeedbackSubmitRequest(
        **expected, agentId=agent, submittedBy="local-review:" + actor
    )
    result = pipe.submit_feedback(request)
    # Verify that the canonical pipeline classified this as neutral and
    # neither an outcome nor a release was recorded.
    status = pipe.learning_status(agent)
    if (
        result.get("status") != "CLASSIFIED"
        or result.get("classifiedOutcome") is not None
        or result.get("outcomeClass") is not None
        or result.get("sentiment") != "REQUIRES_REVIEW"
        or status["outcomeCount"] != 0
        or status["verifiedPositive"] != 0
    ):
        raise ValueError("canonical feedback did not remain neutral")
    return {
        "status": "LOCAL_REVIEW_RECORDED",
        "classification": "SIMULATED",
        "receiptDigest": digest,
        "canonicalFeedbackStatus": result["status"],
        "sentiment": result["sentiment"],
        "outcomeCount": status["outcomeCount"],
        "verifiedPositive": status["verifiedPositive"],
        "feedbackCount": status["feedbackCount"],
        "canonicalEventTypes": publisher.events,
        "durability": "LOCAL_JOURNAL_ONLY",
        "productionPromotionAllowed": False,
        "externalSubmissionAllowed": False,
        "workerExecutionVerified": False,
    }


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError("review envelope too large")
        result = record_neutral_review(json.loads(raw.decode("utf-8")))
    except Exception:
        # Do not log incoming review content or credentials.
        print("invalid or unavailable local review", file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()

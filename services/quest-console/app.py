"""Q.U.E.S.T. Console — read-only dashboard over the Q.U.E.S.T. v3 design spec.

Surfaces: liquidity map, insurance coverage tracker (with verification state),
indicative multi-asset converter, and a settlement *instruction draft* slip.
Nothing here moves funds, submits to a bank, or confirms a payment. Every
request emits a correlationId-tagged event; failures go to the error topic.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, g, jsonify, request, send_from_directory

_shared = os.path.join(os.path.dirname(__file__), "..", "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)

import quest_evidence  # noqa: E402
import quest_spec  # noqa: E402
from benjii_eventbus import TOPICS, EventBus, build_event_bus  # noqa: E402
from benjii_runtime_domain import EventEnvelope  # noqa: E402

SERVICE = "quest-console"
SLIP_DISCLAIMER = (
    "DRAFT SETTLEMENT INSTRUCTION - NOT SUBMITTED TO ANY BANK OR NETWORK. "
    "NOT A PAYMENT CONFIRMATION OR PROOF OF PAYMENT."
)
MAX_AMOUNT = Decimal("1e15")

_log = logging.getLogger(SERVICE)
logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    *,
    spec_path: Optional[os.PathLike] = None,
    evidence_path: Optional[os.PathLike] = None,
    event_bus: Optional[EventBus] = None,
) -> Flask:
    app = Flask(__name__, static_folder=None)
    bus = event_bus or build_event_bus()

    def emit(
        event_type: str,
        payload: Dict[str, Any],
        *,
        topic: str = "infrastructure_status",
        severity: str = "INFO",
    ) -> None:
        env = EventEnvelope.create(
            TOPICS[topic],
            event_type,
            payload,
            correlation_id=g.get("correlation_id"),
            source=SERVICE,
            severity=severity,
        )
        try:
            bus.publish(env)
        finally:
            _log.info(
                json.dumps(
                    {
                        "eventType": event_type,
                        "correlationId": env.correlation_id,
                        "severity": severity,
                    }
                )
            )

    def evidence_report():
        return quest_evidence.validate_register(
            quest_evidence.load_register(evidence_path)
        )

    def spec_and_report():
        spec = quest_spec.load_spec(spec_path)
        evidence = evidence_report()
        return spec, quest_spec.validate_spec(spec, evidence.records)

    @app.before_request
    def _correlate():
        g.correlation_id = (
            request.headers.get("X-Correlation-Id") or f"cor-{uuid.uuid4().hex}"
        )

    @app.after_request
    def _tag(resp):
        resp.headers["X-Correlation-Id"] = g.get("correlation_id", "")
        return resp

    @app.errorhandler(quest_spec.SpecError)
    def _spec_error(exc):
        emit(
            "quest.spec.load_failed",
            {"error": str(exc)},
            topic="infrastructure_errors",
            severity="ERROR",
        )
        return (
            jsonify(
                {
                    "error": "SPEC_UNAVAILABLE",
                    "detail": str(exc),
                    "correlationId": g.correlation_id,
                }
            ),
            503,
        )

    @app.errorhandler(quest_evidence.EvidenceError)
    def _evidence_error(exc):
        emit(
            "quest.evidence.load_failed",
            {"error": str(exc)},
            topic="infrastructure_errors",
            severity="ERROR",
        )
        return (
            jsonify(
                {
                    "error": "EVIDENCE_REGISTER_UNAVAILABLE",
                    "detail": str(exc),
                    "correlationId": g.correlation_id,
                }
            ),
            503,
        )

    @app.get("/healthz")
    def healthz():
        return jsonify({"service": SERVICE, "status": "ok"})

    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/api/spec")
    def api_spec():
        spec, report = spec_and_report()
        emit(
            "quest.spec.read",
            {"ok": report.ok, "unverified": len(report.unverified_claims)},
        )
        return jsonify(
            {
                "spec": spec,
                "validation": report.to_dict(),
                "correlationId": g.correlation_id,
            }
        )

    @app.get("/api/validation")
    def api_validation():
        _, report = spec_and_report()
        sev = "INFO" if report.ok else "WARNING"
        emit(
            "quest.spec.validated",
            {"ok": report.ok, "errors": report.errors},
            severity=sev,
        )
        return jsonify({**report.to_dict(), "correlationId": g.correlation_id})

    @app.get("/api/liquidity-map")
    def api_liquidity():
        spec, _ = spec_and_report()
        emit("quest.liquidity_map.read", {})
        return jsonify(
            {**quest_spec.liquidity_map(spec), "correlationId": g.correlation_id}
        )

    @app.get("/api/insurance")
    def api_insurance():
        spec, _ = spec_and_report()
        emit("quest.insurance.read", {})
        return jsonify(
            {**quest_spec.coverage_summary(spec), "correlationId": g.correlation_id}
        )

    @app.get("/api/evidence")
    def api_evidence():
        report = evidence_report()
        emit(
            "quest.evidence.read",
            {"ok": report.ok, "records": len(report.records)},
            severity="INFO" if report.ok else "WARNING",
        )
        return jsonify(
            {
                **report.to_dict(),
                "requiredApprovals": quest_evidence.REQUIRED_APPROVALS,
                "acceptedDocTypes": {
                    k: sorted(v)
                    for k, v in quest_evidence.DOC_TYPES_BY_CLAIM_PREFIX.items()
                },
                "correlationId": g.correlation_id,
            }
        )

    @app.post("/api/evidence/preview")
    def api_evidence_preview():
        body = request.get_json(silent=True) or {}
        _, report = spec_and_report()
        claim_key = str(body.get("claimKey", "")).strip()
        if claim_key not in {c.key for c in report.claims}:
            return _bad("UNKNOWN_CLAIM", "claimKey must be one of the spec claims")
        try:
            rec = quest_evidence.build_record(
                claim_key=claim_key,
                doc_type=str(body.get("docType", "")).strip(),
                issuer=str(body.get("issuer", "")),
                document_sha256=str(body.get("documentSha256", "")),
                document_ref=str(body.get("documentRef", "")),
                issued_on=str(body.get("issuedOn", "")).strip(),
                expires_on=str(body.get("expiresOn", "")).strip() or None,
                submitted_by=str(body.get("submittedBy", "")),
            )
        except quest_evidence.EvidenceError as exc:
            return _bad("INVALID_EVIDENCE", str(exc))
        existing = next(
            (r for r in evidence_report().records if r["id"] == rec["id"]), None
        )
        emit(
            "quest.evidence.previewed",
            {"id": rec["id"], "claimKey": claim_key, "exists": bool(existing)},
        )
        return jsonify(
            {
                "status": "PREVIEW_NOT_SAVED",
                "record": {k: v for k, v in rec.items() if k != "submitted_at"},
                "existing": existing,
                "nextStep": (
                    "Run quest_evidence.py submit with the original file, then get "
                    f"{quest_evidence.REQUIRED_APPROVALS} independent reviewers to "
                    "run quest_evidence.py review, and land the register change in a PR."
                ),
                "correlationId": g.correlation_id,
            }
        )

    def _bad(code: str, detail: str, status: int = 422):
        emit(
            "quest.request.rejected",
            {"code": code, "detail": detail},
            topic="infrastructure_errors",
            severity="WARNING",
        )
        return (
            jsonify(
                {"error": code, "detail": detail, "correlationId": g.correlation_id}
            ),
            status,
        )

    def _decimal(value: Any, name: str) -> Decimal:
        try:
            d = Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise ValueError(f"{name} must be a number")
        if not d.is_finite() or d <= 0 or d > MAX_AMOUNT:
            raise ValueError(f"{name} must be > 0 and <= {MAX_AMOUNT}")
        return d

    @app.post("/api/convert")
    def api_convert():
        body = request.get_json(silent=True) or {}
        src = str(body.get("from", "")).upper().strip()
        dst = str(body.get("to", "")).upper().strip()
        try:
            amount = _decimal(body.get("amount"), "amount")
        except ValueError as exc:
            return _bad("INVALID_AMOUNT", str(exc))
        if not src or not dst:
            return _bad("INVALID_PAIR", "from and to are required")

        if body.get("manualRate") is not None:
            try:
                rate = _decimal(body["manualRate"], "manualRate")
            except ValueError as exc:
                return _bad("INVALID_RATE", str(exc))
            source = "MANUAL_RATE"
        else:
            spec, _ = spec_and_report()
            fx = spec.get("fx_reference_rates") or {}
            rates = fx.get("rates_to_usd") or {}
            if not fx.get("source") or src not in rates or dst not in rates:
                return _bad(
                    "NO_RATE_SOURCE",
                    f"no configured reference rate for {src}/{dst}; supply manualRate",
                )
            rate = Decimal(str(rates[src])) / Decimal(str(rates[dst]))
            source = str(fx["source"])

        result = (amount * rate).quantize(Decimal("0.00000001"))
        emit("quest.convert.computed", {"from": src, "to": dst, "rateSource": source})
        return jsonify(
            {
                "from": src,
                "to": dst,
                "amount": str(amount),
                "rate": str(rate),
                "result": str(result),
                "rateSource": source,
                "label": "INDICATIVE - NOT AN EXECUTABLE QUOTE",
                "correlationId": g.correlation_id,
            }
        )

    @app.post("/api/settlement-slip")
    def api_settlement_slip():
        body = request.get_json(silent=True) or {}
        required = (
            "payerName",
            "payeeName",
            "payeeAccount",
            "currency",
            "amount",
            "reference",
        )
        missing = [k for k in required if not str(body.get(k, "")).strip()]
        if missing:
            return _bad("MISSING_FIELDS", f"missing: {missing}")
        try:
            amount = _decimal(body["amount"], "amount")
        except ValueError as exc:
            return _bad("INVALID_AMOUNT", str(exc))
        draft_id = f"QDRAFT-{uuid.uuid4().hex[:12].upper()}"
        slip = {
            "draftId": draft_id,
            "status": "DRAFT_NOT_SUBMITTED",
            "disclaimer": SLIP_DISCLAIMER,
            "payerName": str(body["payerName"]).strip(),
            "payeeName": str(body["payeeName"]).strip(),
            "payeeAccount": str(body["payeeAccount"]).strip(),
            "currency": str(body["currency"]).upper().strip(),
            "amount": str(amount),
            "reference": str(body["reference"]).strip(),
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "nextStep": "Release this instruction yourself in your bank's own channel.",
            "correlationId": g.correlation_id,
        }
        emit(
            "quest.settlement_slip.drafted",
            {"draftId": draft_id, "currency": slip["currency"]},
        )
        return jsonify(slip)

    return app


app = create_app()

if __name__ == "__main__":  # pragma: no cover
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))

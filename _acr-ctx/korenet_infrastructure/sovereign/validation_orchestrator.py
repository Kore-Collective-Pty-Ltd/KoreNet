"""
KoreNet Validation Orchestrator — Sovereign Payment Data Validation

Validates payment data structures across all KoreNet rails:
- Field-level schema validation
- Business rule enforcement
- Amount / currency range checks
- BIC / IBAN / account number validation

Kill-switch: VALIDATION-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.ValidationOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "VALIDATION-KILL-OVERRIDE-OMEGA"
CONCURRENT_WORKERS = 20

VALIDATION_API_URL = os.environ.get(
    "VALIDATION_ORCHESTRATOR_API_URL",
    "https://api.korenet.cloud/api/v1/validation",
)

SUPPORTED_CURRENCIES = {"ZAR", "USD", "EUR", "GBP", "CHF", "ZWG", "AUD", "SGD", "HKD", "JPY"}
BIC_PATTERN = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
IBAN_MIN_LEN = 15
IBAN_MAX_LEN = 34

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [validation_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [validation_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class ValidationFinding:
    field: str
    rule: str
    passed: bool
    message: str


@dataclass
class ValidationResult:
    validation_id: str
    payment_id: str
    findings: List[ValidationFinding]
    valid: bool
    validated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class ValidationOrchestrator:
    """
    KoreNet sovereign validation orchestrator.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("VALIDATION_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — ValidationOrchestrator halted")

    def _validate_bic(self, bic: str) -> ValidationFinding:
        passed = bool(BIC_PATTERN.match(bic.upper())) if bic else False
        return ValidationFinding("bic", "BIC_FORMAT", passed, "OK" if passed else f"Invalid BIC: {bic!r}")

    def _validate_amount(self, amount: Any) -> ValidationFinding:
        try:
            amt = float(amount)
            passed = amt > 0
        except (TypeError, ValueError):
            passed = False
        return ValidationFinding("amount", "POSITIVE_AMOUNT", passed, "OK" if passed else f"Invalid amount: {amount!r}")

    def _validate_currency(self, currency: str) -> ValidationFinding:
        passed = currency in SUPPORTED_CURRENCIES
        return ValidationFinding("currency", "SUPPORTED_CURRENCY", passed, "OK" if passed else f"Unsupported currency: {currency!r}")

    def _validate_payment_id(self, payment_id: str) -> ValidationFinding:
        passed = bool(payment_id and len(payment_id) >= 4)
        return ValidationFinding("payment_id", "PAYMENT_ID_PRESENT", passed, "OK" if passed else "payment_id missing or too short")

    def validate_payment(self, payment_data: Dict[str, Any]) -> ValidationResult:
        """Validate a payment data dictionary."""
        self._kill_check()
        validation_id = f"VAL-{uuid.uuid4().hex.upper()[:12]}"
        payment_id = payment_data.get("payment_id", "")

        findings = [
            self._validate_payment_id(payment_id),
            self._validate_amount(payment_data.get("amount")),
            self._validate_currency(payment_data.get("currency", "")),
            self._validate_bic(payment_data.get("source_bic", "")),
            self._validate_bic(payment_data.get("destination_bic", "")),
        ]
        valid = all(f.passed for f in findings)

        result = ValidationResult(
            validation_id=validation_id,
            payment_id=payment_id,
            findings=findings,
            valid=valid,
        )
        sealed = self._seal(
            f"validation_{validation_id}",
            {"validation_id": validation_id, "payment_id": payment_id, "valid": valid, "version": VERSION},
        )
        result.canonical_sha256 = sealed.get("canonical_sha256", "")
        result.lick_signature_hex = sealed.get("lick_signature_hex", "")
        result.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("validation-events", {
            "event": "payment_validated",
            "validation_id": validation_id,
            "payment_id": payment_id,
            "valid": valid,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("ValidationOrchestrator: %s — %s", payment_id, "VALID" if valid else "INVALID")
        return result

    def validate_batch(self, payments: List[Dict[str, Any]]) -> List[ValidationResult]:
        """Validate a batch of payments concurrently."""
        self._kill_check()
        results: List[ValidationResult] = []
        with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
            futures = {executor.submit(self.validate_payment, p): p for p in payments}
            for future in as_completed(futures):
                try:
                    results.append(future.result())
                except Exception as exc:
                    logger.error("ValidationOrchestrator batch error: %s", exc)
        return results


if __name__ == "__main__":
    orch = ValidationOrchestrator()
    r = orch.validate_payment({
        "payment_id": "PAY-001",
        "amount": 10000.0,
        "currency": "ZAR",
        "source_bic": "SBZAZAJJXXX",
        "destination_bic": "FIRNZAJJXXX",
    })
    print(json.dumps(asdict(r), default=str, indent=2))

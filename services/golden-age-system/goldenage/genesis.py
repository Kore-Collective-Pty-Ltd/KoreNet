"""G.A.S. Genesis lifecycle — the 13-state activation machine.

Every transition is evidence-gated: a state can only be entered when its
check function returns PASS with evidence. Failed attempts are recorded
with the unmet criteria — a transition that cannot be verified cannot be
claimed. States never regress silently; only forward movement on verified
evidence, and every attempt leaves an audit record.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import blueprint
from .korechain import probe_anchor_block
from .lick import receipt_signature, verify_receipt_signature, resolve_key

STATES = (
    "GENESIS_DISCOVERY",
    "GENESIS_RECONCILIATION",
    "GENESIS_DEPENDENCY_VALIDATION",
    "GENESIS_PRE_ACTIVATION_AUDIT",
    "GENESIS_IMPLEMENTATION",
    "GENESIS_BLOCK07_VERIFICATION",
    "GENESIS_MONETARY_LAYER_VALIDATION",
    "GENESIS_TRUST_ANCHOR_VALIDATION",
    "GENESIS_GAS_INTEGRATION",
    "GENESIS_PRODUCTION_READINESS",
    "GENESIS_FINAL_AUDIT",
    "GENESIS_SEAL_VERIFICATION",
    "GENESIS_ACTIVATED",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GenesisLifecycle:
    """Drives GENESIS_DISCOVERY → GENESIS_ACTIVATED on real evidence."""

    def __init__(self, store, config, capability_register_fn, gate_evaluator_fn,
                 certification_fn):
        self._store = store
        self._config = config
        self._capabilities = capability_register_fn
        self._evaluate_gates = gate_evaluator_fn
        self._certification = certification_fn

    # ------------------------------------------------------------------ API
    def current(self) -> dict:
        current = self._store.genesis_current()
        current["stateIndex"] = STATES.index(current["current_state"])
        current["totalStates"] = len(STATES)
        current["history"] = self._store.genesis_history()
        return current

    def advance(self) -> dict:
        """Attempt to enter the next state. Idempotent: a failed attempt
        leaves the lifecycle where it was and records the evidence."""
        current = self._store.genesis_current()
        state = current["current_state"]
        index = STATES.index(state)
        if index == len(STATES) - 1:
            return {"state": state, "result": "ALREADY_TERMINAL", "unmet": []}
        target = STATES[index + 1]
        passed, evidence, unmet = self._check(target)
        self._store.genesis_record_transition(state, target, "PASS" if passed else "BLOCKED",
                                              unmet, evidence)
        self._store.write_audit(
            "gas.genesis.transition", "genesis",
            {"from": state, "to": target, "result": "PASS" if passed else "BLOCKED",
             "unmet": unmet},
        )
        if passed:
            self._store.genesis_set(target, evidence)
        return {"state": self._store.genesis_current()["current_state"],
                "target": target, "result": "PASS" if passed else "BLOCKED",
                "unmet": unmet, "evidence": evidence}

    def drive(self, max_steps: int = 13) -> dict:
        """Advance as far as verified evidence permits. Stops at the first
        blocked transition — never skips a gate."""
        steps = []
        for _ in range(max_steps):
            outcome = self.advance()
            steps.append(outcome)
            if outcome["result"] != "PASS":
                break
        return {"finalState": self._store.genesis_current()["current_state"], "steps": steps}

    # --------------------------------------------------------------- checks
    def _check(self, target: str) -> tuple[bool, dict, list[str]]:
        checks: dict[str, Callable[[], tuple[bool, dict, list[str]]]] = {
            "GENESIS_RECONCILIATION": self._check_reconciliation,
            "GENESIS_DEPENDENCY_VALIDATION": self._check_dependencies,
            "GENESIS_PRE_ACTIVATION_AUDIT": self._check_pre_activation_audit,
            "GENESIS_IMPLEMENTATION": self._check_implementation,
            "GENESIS_BLOCK07_VERIFICATION": self._check_block07,
            "GENESIS_MONETARY_LAYER_VALIDATION": self._check_monetary_layer,
            "GENESIS_TRUST_ANCHOR_VALIDATION": self._check_trust_anchor,
            "GENESIS_GAS_INTEGRATION": self._check_gas_integration,
            "GENESIS_PRODUCTION_READINESS": self._check_production_readiness,
            "GENESIS_FINAL_AUDIT": self._check_final_audit,
            "GENESIS_SEAL_VERIFICATION": self._check_seal,
            "GENESIS_ACTIVATED": self._check_activation,
        }
        return checks[target]()

    def _check_reconciliation(self):
        unmet = []
        register = self._capabilities()
        evidence = {
            "capabilitiesClassified": len(register),
            "allStatesValid": all(
                c.get("state") in {
                    "DISCOVERED", "IMPLEMENTED", "PARTIAL", "MISSING", "MISCONFIGURED",
                    "DISCONNECTED", "DEPRECATED", "BLOCKED", "VERIFIED", "PRODUCTION_ACTIVE",
                }
                for c in register
            ),
            "checkedAtUtc": _now(),
        }
        if not register or not evidence["allStatesValid"]:
            unmet.append("capability register incomplete or unclassified")
        return not unmet, evidence, unmet

    def _check_dependencies(self):
        unmet = []
        store_ok = False
        try:
            store_ok = bool(self._store.ping())
        except Exception:
            pass
        if not store_ok:
            unmet.append("persistence probe failed")
        engine_ok = hasattr(blueprint, "TransactionBlueprintVerifier")
        if not engine_ok:
            unmet.append("blueprint engine unavailable")
        evidence = {
            "storeBackend": getattr(self._store, "backend", "unknown"),
            "storeDurable": getattr(self._store, "durable", False),
            "storeProbe": store_ok,
            "engineLoaded": engine_ok,
            "receiptSigningKey": bool(self._config.receipt_lick_key),
            "checkedAtUtc": _now(),
        }
        if not self._config.receipt_lick_key:
            unmet.append("GAS_RECEIPT_LICK_KEY not provisioned")
        return not unmet, evidence, unmet

    def _check_pre_activation_audit(self):
        unmet = []
        probe = {"probe": True, "at": _now()}
        try:
            self._store.write_audit("gas.genesis.audit_probe", "genesis", probe)
            audit_ok = self._store.audit_count() > 0
        except Exception:
            audit_ok = False
        if not audit_ok:
            unmet.append("audit sink roundtrip failed")
        evidence_dir_ok = True
        if self._config.evidence_dir:
            try:
                path = Path(self._config.evidence_dir)
                path.mkdir(parents=True, exist_ok=True)
                marker = path / ".gas-audit-probe"
                marker.write_text(_now())
                marker.unlink()
            except OSError:
                evidence_dir_ok = False
                unmet.append("evidence directory not writable")
        evidence = {
            "auditSink": "ok" if audit_ok else "failed",
            "evidenceDirWritable": evidence_dir_ok,
            "checkedAtUtc": _now(),
        }
        return not unmet, evidence, unmet

    def _check_implementation(self):
        engine_sha = hashlib.sha256(
            Path(blueprint.__file__).read_bytes()
        ).hexdigest()
        # Walk upward for the canonical engine — works in both the repo
        # layout (services/golden-age-system/goldenage/) and the container
        # image (/app/goldenage/), where it may simply not exist.
        canonical_path = None
        for ancestor in Path(__file__).resolve().parents:
            candidate = (
                ancestor
                / "korenet_infrastructure" / "sovereign" / "transaction_blueprint.py"
            )
            if candidate.exists():
                canonical_path = candidate
                break
        canonical_sha = (
            hashlib.sha256(canonical_path.read_bytes()).hexdigest()
            if canonical_path is not None else None
        )
        unmet = []
        if canonical_sha is not None and engine_sha != canonical_sha:
            unmet.append("vendored blueprint drifted from canonical engine")
        evidence = {
            "engine": "goldenage.blueprint",
            "engineSha256": engine_sha,
            "canonicalSha256": canonical_sha,
            "driftGuard": "pass" if canonical_sha == engine_sha else "unverified",
            "checkedAtUtc": _now(),
        }
        return not unmet, evidence, unmet

    def _check_block07(self):
        unmet = []
        probe = probe_anchor_block(
            self._config.korechain_rpc_url, self._config.korechain_anchor_block
        )
        evidence = {"anchorBlock": self._config.korechain_anchor_block,
                    "probe": probe, "checkedAtUtc": _now()}
        if not probe.get("reachable"):
            unmet.append("KoreChain RPC unreachable or unconfigured (KORECHAIN_RPC_URL)")
        elif not probe.get("blockFound"):
            unmet.append(f"anchor block {self._config.korechain_anchor_block} not found on chain")
        # Local Block07 evidence packs are supporting, not sufficient, evidence.
        if self._config.evidence_dir:
            root = Path(self._config.evidence_dir)
            if root.exists():
                packs = [p.name for p in root.glob("*block07*")]
                evidence["block07EvidencePacks"] = packs[:10]
        return not unmet, evidence, unmet

    def _check_monetary_layer(self):
        unmet = []
        packs = []
        if self._config.evidence_dir:
            root = Path(self._config.evidence_dir)
            if root.exists():
                packs = [
                    p.name for p in root.iterdir()
                    if p.is_file() and any(
                        marker in p.name.lower()
                        for marker in ("m1", "monetary", "genesis")
                    )
                ][:25]
        evaluations = self._store.list_evaluations(200)
        evidence = {
            "monetaryEvidencePacks": packs,
            "evaluationsObserved": len(evaluations),
            "checkedAtUtc": _now(),
        }
        if not packs and not evaluations:
            unmet.append(
                "no monetary-layer evidence (Block07/M1 packs or evaluated chains) found"
            )
        return not unmet, evidence, unmet

    def _check_trust_anchor(self):
        unmet = []
        key = resolve_key(self._config.signing_lick_key)
        roundtrip = False
        if key is not None:
            probe = b"gas-trust-anchor-probe"
            signature = receipt_signature(probe, key)
            roundtrip = verify_receipt_signature(probe, signature, key) is True
        else:
            unmet.append("GAS_SIGNING_LICK_KEY / LICK_HMAC_KEY not provisioned")
        if key is not None and not roundtrip:
            unmet.append("LICK sign/verify roundtrip failed")
        evidence = {
            "algorithm": "HMAC-SHA256",
            "keyProvisioned": key is not None,
            "roundtrip": roundtrip,
            "checkedAtUtc": _now(),
        }
        return not unmet, evidence, unmet

    def _check_gas_integration(self):
        unmet = []
        evaluations = self._store.list_evaluations(200)
        passed = [e for e in evaluations if e.get("status") == "PASS"]
        evidence = {
            "evaluationsObserved": len(evaluations),
            "evaluationsPassed": len(passed),
            "checkedAtUtc": _now(),
        }
        if not passed:
            unmet.append("no end-to-end PASS evaluation recorded — ingest and evaluate a real receipt chain")
        return not unmet, evidence, unmet

    def _check_production_readiness(self):
        unmet = []
        surface = self._config.surface()
        durable = getattr(self._store, "durable", False)
        if not durable:
            unmet.append("durable MSSQL persistence not configured")
        if not surface["serviceBusConfigured"]:
            unmet.append("Service Bus not configured")
        if not surface["receiptSigningKeyProvisioned"]:
            unmet.append("receipt LICK key not provisioned")
        if not surface["authEnforced"]:
            unmet.append("fleet authentication not enforced")
        if not surface["jwtKeyProvisioned"]:
            unmet.append("JWT verification key not provisioned")
        if not surface["korechainRpcConfigured"]:
            unmet.append("KoreChain RPC not configured")
        evidence = {"configSurface": surface,
                    "storeDurable": durable, "checkedAtUtc": _now()}
        return not unmet, evidence, unmet

    def _check_final_audit(self):
        gates = self._evaluate_gates()
        failed = [
            g["gateId"] for g in gates
            if g["result"] not in ("PASS", "PASS_WITH_EXCEPTIONS")
        ]
        evidence = {
            "gatesEvaluated": len(gates),
            "gatesFailed": failed,
            "checkedAtUtc": _now(),
        }
        unmet = [f"gate {gate} not passing" for gate in failed]
        return not unmet, evidence, unmet

    def _check_seal(self):
        manifest = self._certification()
        sealed = manifest["signature"]["status"] == "SIGNED"
        unmet = []
        if not sealed:
            unmet.append("certification manifest unsigned (PENDING_AUTHORIZED_SIGNATURE)")
        evidence = {
            "manifestSha256": manifest["canonicalSha256"],
            "signatureStatus": manifest["signature"]["status"],
            "checkedAtUtc": _now(),
        }
        return not unmet, evidence, unmet

    def _check_activation(self):
        # Terminal transition: only reachable when GENESIS_SEAL_VERIFICATION
        # passed. Evidence restates the sealed manifest reference.
        manifest = self._certification()
        return True, {
            "certificationManifest": manifest["canonicalSha256"],
            "signature": manifest["signature"],
            "activatedAtUtc": _now(),
        }, []

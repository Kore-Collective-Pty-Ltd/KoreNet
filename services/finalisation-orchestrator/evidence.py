"""OmegaFinal terminal flags, register-verdict parsing, and the evidence cache
the orchestrator carries between cycles.

Evidence model (from omegaFinalProductionLiveRunbookHandler.ts): a flag is
VERIFIED only when a sealed evidence artifact in the executor's
KORENET_EVIDENCE_DIR — addressed by sha256 digest, re-hashed byte-exact —
explicitly attests terminalFlag=<flag> with verdict VERIFIED. The
orchestrator never asserts a flag itself; it supplies digests it has
discovered from evidence-producing runbook results or owner-pinned config."""
import hashlib
import json
import re
from typing import Any

OMEGAFINAL_TERMINAL_FLAGS = [
    "OMEGAFINAL_PRODUCTION_VERIFIED",
    "GENESIS_FINALISED",
    "GENESIS_SEALED",
    "ETERNAL_SEAL_VERIFIED",
    "CORE_VERIFIED",
    "REGIONS_VERIFIED",
    "BANKS_INDEPENDENTLY_CLASSIFIED",
    "LEDGERS_RECONCILED",
    "EVIDENCE_VERIFIED",
    "FLIGHT_RECORDER_VERIFIED",
    "DELIVERY_FINALITY_READY",
    "OBSERVABILITY_READY",
    "SECURITY_VERIFIED",
    "DR_VERIFIED",
    "PRODUCTION_DATA_AUTHORITY_VERIFIED",
]

_SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")


class EvidenceCache:
    """flag -> sha256 digest of a sealed artifact that attests the flag.
    Rebuilt each process lifetime; seeded from owner-pinned config and
    grown from evidence-producing runbook results."""

    def __init__(self, pinned: dict[str, str] | None = None):
        self._map: dict[str, str] = {}
        for flag, digest in (pinned or {}).items():
            if flag in OMEGAFINAL_TERMINAL_FLAGS and _SHA256_RE.match(digest.strip()):
                self._map[flag] = digest.strip().lower()

    @property
    def terminal_evidence(self) -> dict[str, str]:
        return dict(self._map)

    def absorb_result(self, result: dict[str, Any]) -> list[str]:
        """Scan a runbook result for sealed artifacts that attest terminal
        flags. Returns the list of flags newly captured."""
        captured: list[str] = []
        for artifact in _iter_artifacts(result):
            flag = artifact.get("terminalFlag")
            verdict = str(artifact.get("verdict", artifact.get("status", ""))).upper()
            digest = artifact.get("digest") or artifact.get("sha256") or artifact.get("evidenceDigest")
            if (
                isinstance(flag, str)
                and flag in OMEGAFINAL_TERMINAL_FLAGS
                and verdict == "VERIFIED"
                and isinstance(digest, str)
                and _SHA256_RE.match(digest.strip())
                and artifact.get("independentlyVerified") is True
            ):
                d = digest.strip().lower()
                if self._map.get(flag) != d:
                    self._map[flag] = d
                    captured.append(flag)
        return captured


def _iter_artifacts(node: Any, depth: int = 0):
    """Walk a runbook result object and yield dicts that look like sealed
    evidence artifacts (terminalFlag + digest)."""
    if depth > 8:
        return
    if isinstance(node, dict):
        if "terminalFlag" in node and (
            "digest" in node or "sha256" in node or "evidenceDigest" in node
        ):
            yield node
        for v in node.values():
            yield from _iter_artifacts(v, depth + 1)
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from _iter_artifacts(item, depth + 1)


def parse_register_verdict(result: dict[str, Any]) -> dict[str, dict]:
    """Extract per-flag verdicts from an OmegaFinal register result."""
    terminal = result.get("terminalState") or {}
    verdicts: dict[str, dict] = {}
    for entry in terminal.get("flagEvidence") or []:
        verdicts[entry["flag"]] = entry
    for flag in OMEGAFINAL_TERMINAL_FLAGS:
        verdicts.setdefault(
            flag,
            {
                "flag": flag,
                "status": terminal.get("flags", {}).get(flag, "NOT_CLAIMED"),
                "evidenceStatus": "NO_EVIDENCE_SUPPLIED",
                "detail": "flag absent from register verdict",
            },
        )
    return {
        "claimed": bool(terminal.get("claimed", False)),
        "verifiedFlagCount": terminal.get("verifiedFlagCount", 0),
        "flags": verdicts,
    }


def parse_pinned_evidence(raw: str) -> dict[str, str]:
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("FIN_TERMINAL_EVIDENCE_JSON must be a JSON object")
    return {k: v for k, v in data.items() if isinstance(v, str)}

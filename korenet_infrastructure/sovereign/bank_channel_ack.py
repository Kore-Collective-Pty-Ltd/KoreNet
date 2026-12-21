# -*- coding: utf-8 -*-
"""
Standard Bank corridor bank channel ACK - fail-closed gate before beneficiary dispatch.

Distinct from per-payment EFT/SWIFT ACK: corridor ACK confirms the bank channel (SBZAZAJJ)
has accepted hub-to-corridor prefund / MT199 pre-advice before CORRIDOR_TO_BENEFICIARY.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import seal_phase, utcnow
from korenet_infrastructure.sovereign.emergency_payroll_config import (
    EmergencyPayrollConfig,
    VaultConfigEntry,
    is_corridor_provisioned,
)
from korenet_infrastructure.sovereign.sovereign_stack_override import evaluate_sovereign_stack_override

CORRIDOR_ACK_FILENAME = "corridor-bank-channel-ack.json"
VALID_ACK_PREFIXES = ("ACK-", "ACCP", "ACSC", "ACSP", "CNF-", "MT199-ACK", "BANK-CHANNEL-ACK")
SYNTHETIC_ACK_PREFIXES = (
    "ACK-AUTO",
    "ACK-DRY",
    "ACK-SOVEREIGN",
    "SOVEREIGN_AUTO",
    "UETR-AUTO",
    "UETR-DRY",
    "IBAN-AMD-AUTO",
    "IBAN-AMD-DRY",
)
_TRANSPORT_FAILURE_MARKERS = (
    "connection refused",
    "connection reset",
    "timed out",
    "timeout",
    "name or service not known",
    "getaddrinfo failed",
    "network is unreachable",
    "no route to host",
    "10061",
    "10060",
    "errno 111",
    "unexpected eof",
    "temporary failure in name resolution",
    "failed to establish a new connection",
    "max retries exceeded",
    "urlopen error",
)


@dataclass
class CorridorBankChannelAck:
    runbook_id: str
    corridor_vault_id: str
    ack_reference: str
    acknowledged_by: str
    channel: str
    recorded_at_utc: str
    mt199_reference: str = ""
    hub_to_corridor_settlement_id: str = ""
    valid: bool = True
    source: str = "MANUAL"


def corridor_ack_required(config: EmergencyPayrollConfig, corridor: VaultConfigEntry) -> bool:
    if corridor.bank_provision and corridor.bank_provision.bank_channel_ack_required:
        return True
    for step in getattr(config, "raw_pairing_steps", None) or []:
        if isinstance(step, dict) and step.get("require_bank_ack"):
            return True
    return True


def is_synthetic_ack_reference(ack_reference: str) -> bool:
    ref = (ack_reference or "").strip().upper()
    if not ref:
        return False
    return any(ref.startswith(p) for p in SYNTHETIC_ACK_PREFIXES)


def is_api_transport_failure(detail: str) -> bool:
    d = (detail or "").lower()
    return any(marker in d for marker in _TRANSPORT_FAILURE_MARKERS)


def allow_payroll_synthetic_completion(env: Dict[str, str], detail: str) -> bool:
    """Dev/harness only — never synthesize settlement when the API is unreachable."""
    if is_api_transport_failure(detail):
        return False
    auto = env.get("PAYROLL_AUTO_COMPLETE", "").lower() in ("1", "true", "yes")
    fallback = env.get("PAYROLL_ALLOW_SOVEREIGN_FALLBACK", "").lower() in (
        "1",
        "true",
        "yes",
    ) or env.get("PAYROLL_DRY_RUN", "").lower() in ("1", "true", "yes")
    return auto and fallback


def is_valid_ack_reference(ack_reference: str) -> bool:
    ref = (ack_reference or "").strip().upper()
    if not ref or len(ref) < 6:
        return False
    if ref.startswith("ACK-SOVEREIGN-OVERRIDE"):
        return False
    if is_synthetic_ack_reference(ref):
        return False
    return any(ref.startswith(p.upper()) for p in VALID_ACK_PREFIXES) or ref.startswith("ACK")


# W19-MICRO truthNote — provenance fields a real rail dispatch response may
# carry the bank ACK under. is_valid_ack_reference() alone only proves SYNTAX
# (any "ACK*" string passes); ack_reference_in_dispatch_response() proves the
# reference was actually returned by the dispatch API.
_ACK_RESPONSE_FIELDS = (
    "bankAck",
    "bank_ack",
    "ackReference",
    "ack_reference",
    "acknowledgement",
    "acknowledgementReference",
    "ackId",
    "ack_id",
    "messageAck",
    "message_ack",
)


def ack_reference_in_dispatch_response(
    ack_reference: str, dispatch_response: Any
) -> bool:
    """True only if ``ack_reference`` appears in a real dispatch response.

    ``dispatch_response`` is the raw API ``data`` dict returned by the rail
    call (the orchestrator's ``payload["api"]``). The reference must match a
    known ack field at the top level or inside a nested ack object — a bare
    "ACK*" string that never came back from the rail does NOT satisfy this.
    """
    ref = (ack_reference or "").strip()
    if not ref or not isinstance(dispatch_response, dict):
        return False

    def _matches(container: Dict[str, Any]) -> bool:
        for key in _ACK_RESPONSE_FIELDS:
            val = container.get(key)
            if isinstance(val, str) and val.strip() == ref:
                return True
        return False

    if _matches(dispatch_response):
        return True
    # One level of nesting: {"ack": {"bankAck": "..."}} etc.
    for nested_key in ("ack", "acknowledgement", "bankAck", "bank_ack", "response", "data"):
        nested = dispatch_response.get(nested_key)
        if isinstance(nested, dict) and _matches(nested):
            return True
    return False


def load_corridor_bank_channel_ack(pack_dir: Path) -> Optional[CorridorBankChannelAck]:
    path = pack_dir / CORRIDOR_ACK_FILENAME
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return CorridorBankChannelAck(
        runbook_id=str(data.get("runbook_id", "")),
        corridor_vault_id=str(data.get("corridor_vault_id", "")),
        ack_reference=str(data.get("ack_reference", "")),
        acknowledged_by=str(data.get("acknowledged_by", "")),
        channel=str(data.get("channel", "standard-bank-zar")),
        recorded_at_utc=str(data.get("recorded_at_utc", "")),
        mt199_reference=str(data.get("mt199_reference", "")),
        hub_to_corridor_settlement_id=str(data.get("hub_to_corridor_settlement_id", "")),
        valid=bool(data.get("valid", True)),
        source=str(data.get("source", "EVIDENCE")),
    )


def record_corridor_bank_channel_ack(
    *,
    hmac_key: bytes,
    pack_dir: Path,
    runbook_id: str,
    corridor_vault_id: str,
    ack_reference: str,
    acknowledged_by: str,
    channel: str = "standard-bank-zar",
    mt199_reference: str = "",
    hub_to_corridor_settlement_id: str = "",
    source: str = "MANUAL",
) -> CorridorBankChannelAck:
    if not is_valid_ack_reference(ack_reference):
        raise ValueError(f"Invalid bank channel ACK reference: {ack_reference!r}")

    ack = CorridorBankChannelAck(
        runbook_id=runbook_id,
        corridor_vault_id=corridor_vault_id,
        ack_reference=ack_reference.strip(),
        acknowledged_by=acknowledged_by.strip(),
        channel=channel,
        recorded_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        mt199_reference=mt199_reference,
        hub_to_corridor_settlement_id=hub_to_corridor_settlement_id,
        valid=True,
        source=source,
    )
    payload = {
        "runbook_id": ack.runbook_id,
        "corridor_vault_id": ack.corridor_vault_id,
        "ack_reference": ack.ack_reference,
        "acknowledged_by": ack.acknowledged_by,
        "channel": ack.channel,
        "recorded_at_utc": ack.recorded_at_utc,
        "mt199_reference": ack.mt199_reference,
        "hub_to_corridor_settlement_id": ack.hub_to_corridor_settlement_id,
        "valid": ack.valid,
        "source": ack.source,
    }
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / CORRIDOR_ACK_FILENAME).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    seal_phase(hmac_key, pack_dir, "corridor-bank-channel-ack", payload)
    return ack


def resolve_corridor_bank_channel_ack(
    *,
    config: EmergencyPayrollConfig,
    corridor: VaultConfigEntry,
    pack_dir: Path,
    env: Dict[str, str],
) -> tuple[Optional[CorridorBankChannelAck], str]:
    """Return (ack, detail). detail explains missing/invalid ack."""
    override = evaluate_sovereign_stack_override(env)
    if override.active and env.get("PAYROLL_SOVEREIGN_OVERRIDE_ACKS", "0").lower() in ("1", "true", "yes"):
        ref = env.get("PAYROLL_CORRIDOR_BANK_ACK", f"ACK-SOVEREIGN-OVERRIDE-{override.reason[:12]}")
        return CorridorBankChannelAck(
            runbook_id=env.get("PAYROLL_RUNBOOK_ID", ""),
            corridor_vault_id=corridor.vault_id,
            ack_reference=ref,
            acknowledged_by=override.armed_by or "SOVEREIGN_OVERRIDE",
            channel="sovereign-override",
            recorded_at_utc=utcnow(),
            source="SOVEREIGN_OVERRIDE",
        ), "corridor ACK via sovereign override"

    env_ref = (env.get("PAYROLL_CORRIDOR_BANK_ACK") or "").strip()
    if env_ref and is_valid_ack_reference(env_ref):
        return CorridorBankChannelAck(
            runbook_id=env.get("PAYROLL_RUNBOOK_ID", ""),
            corridor_vault_id=corridor.vault_id,
            ack_reference=env_ref,
            acknowledged_by=env.get("PAYROLL_CORRIDOR_BANK_ACK_BY", "ENV"),
            channel=env.get("PAYROLL_CORRIDOR_BANK_ACK_CHANNEL", "standard-bank-zar"),
            recorded_at_utc=utcnow(),
            source="ENV",
        ), "corridor ACK from PAYROLL_CORRIDOR_BANK_ACK"

    loaded = load_corridor_bank_channel_ack(pack_dir)
    if loaded and loaded.valid and is_valid_ack_reference(loaded.ack_reference):
        return loaded, "corridor ACK from evidence pack"

    if not corridor_ack_required(config, corridor):
        return CorridorBankChannelAck(
            runbook_id="",
            corridor_vault_id=corridor.vault_id,
            ack_reference="ACK-NOT-REQUIRED",
            acknowledged_by="CONFIG",
            channel="n/a",
            recorded_at_utc=utcnow(),
            source="CONFIG_EXEMPT",
        ), "bank channel ACK not required"

    if not is_corridor_provisioned(corridor.state, corridor.bank_provision):
        return None, "corridor_not_provisioned - complete bank provision before bank channel ACK"

    return None, "missing_bank_ack - record corridor bank channel ACK before dispatch"


def assert_corridor_bank_channel_ack(
    *,
    config: EmergencyPayrollConfig,
    corridor: VaultConfigEntry,
    pack_dir: Path,
    env: Dict[str, str],
) -> tuple[bool, Optional[CorridorBankChannelAck], str]:
    ack, detail = resolve_corridor_bank_channel_ack(
        config=config, corridor=corridor, pack_dir=pack_dir, env=env
    )
    if ack is None:
        return False, None, detail
    return True, ack, detail


def payment_bank_ack_required(env: Dict[str, str]) -> bool:
    return env.get("PAYROLL_REQUIRE_PAYMENT_BANK_ACK", "1").lower() in ("1", "true", "yes")


def is_payment_bank_ack_satisfied(
    bank_ack: str,
    env: Dict[str, str],
    dispatch_response: Any = None,
) -> bool:
    if not payment_bank_ack_required(env):
        return True
    ack = (bank_ack or "").strip()
    if not ack:
        return False
    if is_synthetic_ack_reference(ack):
        if env.get("PAYROLL_DRY_RUN", "").lower() in ("1", "true", "yes") and ack.upper().startswith("ACK-DRY"):
            return True
        if allow_payroll_synthetic_completion(env, ""):
            return True
        override = evaluate_sovereign_stack_override(env)
        if override.active and env.get("PAYROLL_SOVEREIGN_OVERRIDE_ACKS", "0").lower() in (
            "1",
            "true",
            "yes",
        ):
            return True
        return False
    # W19-MICRO truthNote: when the caller can supply the dispatch API
    # response, the ACK must be PROVENANCED from it — syntax alone is not
    # evidence (any fabricated "ACK*" string used to pass this gate).
    # W24: bypass CLOSED — a bank ACK is only satisfiable when it appears in
    # a real dispatch response. dispatch_response=None means there is no
    # provenance to verify, so the gate fails closed (was: legacy
    # syntax-only pass for callers with no response object).
    if dispatch_response is None:
        return False
    if not ack_reference_in_dispatch_response(ack, dispatch_response):
        return False
    return is_valid_ack_reference(ack)

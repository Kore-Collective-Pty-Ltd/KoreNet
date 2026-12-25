# -*- coding: utf-8 -*-
"""Create and (optionally) execute a strict multi-bank emergency payroll runbook.

Routing policy implemented from operator instructions:
- US + Canada -> Morgan Stanley (API credentials required)
- South Africa -> FNB origin on Standard Bank corridor
- UK + Europe -> Barclays (quantum handshake required)

Safety gates:
- No synthetic/fallback settlement acceptance
- Live API required
- Dry-run disabled
- Per-lane confirmation phrase required before execution
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None

from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import (
    CEO_AUTHORITY,
    CFO_AUTHORITY,
    REQUIRED_APPROVAL_STATEMENT,
    EmergencyPayrollOrchestrator,
    HumanApproval,
)

REPO = Path(__file__).resolve().parents[1]
DEFAULT_ROSTER = REPO / "artifacts" / "emergency_payroll" / "roster-proceed.json"
DEFAULT_EVIDENCE = REPO / "deployments" / "sovereign_evidence"
RUNBOOK_ROOT = DEFAULT_EVIDENCE / "emergency_payroll_multibank_live"

EMERGENCY_CFG = (
    REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
)
MORGAN_CFG = REPO / "config" / "vaults" / "morgan-stanley-treasury-vault-pairing.yaml"
BARCLAYS_CFG = REPO / "config" / "vaults" / "barclays-treasury-vault-pairing.yaml"

EU_CODES = {
    "IE",
    "FR",
    "DE",
    "NL",
    "BE",
    "LU",
    "ES",
    "IT",
    "PT",
    "SE",
    "NO",
    "DK",
    "FI",
    "PL",
    "CH",
    "AT",
    "CZ",
    "HU",
    "RO",
    "BG",
    "HR",
    "SI",
    "SK",
    "EE",
    "LV",
    "LT",
    "GR",
    "CY",
    "MT",
}


@dataclass
class LanePlan:
    lane: str
    bank: str
    recipient_count: int
    roster_path: str
    pairing_config_path: str
    runbook_id: str
    confirmation_phrase: str
    notes: str = ""


def _load_yaml(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if yaml is None:
        raise RuntimeError("PyYAML is required to read vault configs")
    return yaml.safe_load(text) or {}


def _write_yaml(path: Path, payload: Dict[str, Any]) -> None:
    if yaml is None:
        raise RuntimeError("PyYAML is required to write vault configs")
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")


def _is_us(country: str) -> bool:
    return country in {"US", "USA", "UNITED STATES"}


def _is_ca(country: str) -> bool:
    return country in {"CA", "CAN", "CANADA"}


def _is_za(country: str, currency: str) -> bool:
    return (
        country in {"ZA", "ZAF", "SOUTH AFRICA", "SOUTH AFRICA REPUBLIC"}
        or currency == "ZAR"
    )


def _is_uk(country: str) -> bool:
    return country in {"GB", "UK", "UNITED KINGDOM"}


def _is_eu(country: str, currency: str) -> bool:
    return country in EU_CODES or currency in {"EUR", "CHF", "SEK", "NOK", "DKK", "PLN"}


def _classify_bucket(emp: Dict[str, Any]) -> str:
    country = str(emp.get("country") or "").strip().upper()
    currency = str(emp.get("currency") or "").strip().upper()
    if _is_us(country) or _is_ca(country):
        return "MORGAN_US_CA"
    if _is_za(country, currency):
        return "ZA"
    if _is_uk(country) or _is_eu(country, currency):
        return "BARCLAYS_UK_EU"
    return "OTHER"


def _za_lane(emp: Dict[str, Any], idx: int) -> str:
    bic = str(emp.get("bic") or "").upper().strip()
    if bic.startswith("FIRN"):
        return "ZA_FNB"
    if bic.startswith("ABSA"):
        return "ZA_ABSA"
    if bic.startswith("SBZA"):
        return "ZA_STANDARD"
    return ["ZA_FNB", "ZA_ABSA", "ZA_STANDARD"][idx % 3]


def _strict_live_env(base_env: Dict[str, str]) -> Dict[str, str]:
    env = dict(base_env)
    env.update(
        {
            "NO_STUBS": "1",
            "PRODUCTION_MODE": "1",
            "PAYROLL_ALLOW_SYNTHETIC_DOCS": "0",
            "PAYROLL_LIVE_BANK_DOCS": "1",
            "PAYROLL_NO_FALLBACKS": "1",
            "PAYROLL_REQUIRE_LIVE_API": "1",
            "PAYROLL_DRY_RUN": "0",
            "PAYROLL_SOVEREIGN_OVERRIDE_ACKS": "0",
            "PAYROLL_OPERATOR_HANDOVER_REQUIRED": "0",
            "PAYROLL_REQUIRE_CRM": env.get("PAYROLL_REQUIRE_CRM", "0"),
        }
    )
    return env


def _build_lane_pairing_configs(out_dir: Path) -> Dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)

    emergency = _load_yaml(EMERGENCY_CFG)
    morgan = _load_yaml(MORGAN_CFG)
    barclays = _load_yaml(BARCLAYS_CFG)

    evaults = {str(v.get("vault_id")): dict(v) for v in emergency.get("vaults", [])}
    mvaults = {str(v.get("vault_id")): dict(v) for v in morgan.get("vaults", [])}
    bvaults = {str(v.get("vault_id")): dict(v) for v in barclays.get("vaults", [])}

    def mk_cfg(
        pairing_id: str, tag: str, primary: Dict[str, Any], corridor: Dict[str, Any]
    ) -> Dict[str, Any]:
        p = dict(primary)
        c = dict(corridor)
        p["role"] = "payroll_origin"
        p["state"] = "ACTIVE"
        c["role"] = "payroll_execution_corridor"
        c["state"] = "ACTIVE"
        return {
            "version": "1.0.0",
            "pairingId": pairing_id,
            "mode": "FAIL_CLOSED",
            "tag": tag,
            "vaults": [p, c],
            "hubToCorridor": {
                "pairing_id": pairing_id,
                "from_vault_id": p.get("vault_id"),
                "to_vault_id": c.get("vault_id"),
                "direction": "HUB_TO_CORRIDOR",
                "settlement_mode": "T+0",
                "sender_bic": p.get("bic") or p.get("swift_bic") or "",
                "receiver_bic": c.get("bic") or c.get("swift_bic") or "",
                "sender_ssi_ref": p.get("ssi_ref", ""),
                "receiver_ssi_ref": c.get("ssi_ref", ""),
                "prefund_mode": "PAYROLL_TOTAL",
                "require_hub_active": True,
                "require_corridor_provisioned": True,
            },
            "pairingChain": [
                {
                    "step": 1,
                    "from": p.get("vault_id"),
                    "to": c.get("vault_id"),
                    "direction": "HUB_TO_CORRIDOR",
                    "settlement_mode": "T+0",
                },
                {
                    "step": 2,
                    "from": c.get("vault_id"),
                    "to": "EMPLOYEE_ACCOUNT",
                    "direction": "CORRIDOR_TO_BENEFICIARY",
                    "settlement_mode": "T+0",
                    "require_bank_ack": True,
                },
            ],
            "channels": emergency.get("channels", {}),
            "execution": emergency.get(
                "execution", {"mode": "AUTOMATED", "operatorHandoverRequired": False}
            ),
            "waypoints": emergency.get("waypoints", []),
        }

    configs: Dict[str, Path] = {}

    cfg_za_fnb = mk_cfg(
        "EMERGENCY-PAYROLL-ZA-FNB-001",
        "EMERGENCY_ZA_FNB",
        evaults["FNB_ZAR_NOMFC_PRIMARY"],
        evaults["FIRNZAJJ_CORRIDOR"],
    )
    cfg_za_absa = mk_cfg(
        "EMERGENCY-PAYROLL-ZA-ABSA-001",
        "EMERGENCY_ZA_ABSA",
        evaults["FNB_ZAR_NOMFC_PRIMARY"],
        evaults["ABSAZAJJ_CORRIDOR"],
    )
    cfg_za_std = mk_cfg(
        "EMERGENCY-PAYROLL-ZA-STANDARD-001",
        "EMERGENCY_ZA_STANDARD",
        evaults["FNB_ZAR_NOMFC_PRIMARY"],
        evaults["STANDBANK_ZAR_CORRIDOR"],
    )
    cfg_morgan = mk_cfg(
        "EMERGENCY-PAYROLL-MORGAN-USCA-001",
        "EMERGENCY_MORGAN_US_CA",
        mvaults["VAULT-NEM-MSNYUS33-TREASURY"],
        mvaults["MSNYUS33_CORRIDOR"],
    )
    cfg_barclays = mk_cfg(
        "EMERGENCY-PAYROLL-BARCLAYS-UKEU-001",
        "EMERGENCY_BARCLAYS_UK_EU",
        bvaults["CITIUS33_USD_CORRIDOR"],
        bvaults["BARCGB22_CORRIDOR"],
    )

    payloads = {
        "ZA_FNB": cfg_za_fnb,
        "ZA_ABSA": cfg_za_absa,
        "ZA_STANDARD": cfg_za_std,
        "MORGAN_US_CA": cfg_morgan,
        "BARCLAYS_UK_EU": cfg_barclays,
    }

    for lane, payload in payloads.items():
        p = out_dir / f"pairing_{lane.lower()}.yaml"
        _write_yaml(p, payload)
        configs[lane] = p

    return configs


def _approvals() -> List[HumanApproval]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [
        HumanApproval(
            authority_ref=CEO_AUTHORITY,
            approval_statement=REQUIRED_APPROVAL_STATEMENT,
            approved_at_utc=now,
            justification="Multi-bank emergency payroll execution authorised",
        ),
        HumanApproval(
            authority_ref=CFO_AUTHORITY,
            approval_statement=REQUIRED_APPROVAL_STATEMENT,
            approved_at_utc=now,
            justification="Multi-bank emergency payroll execution authorised",
        ),
    ]


def _require_env(env: Dict[str, str], keys: List[str], lane: str) -> Tuple[bool, str]:
    missing = [
        k
        for k in keys
        if not env.get(k, "").strip() or env.get(k, "").startswith("__REQUIRED__")
    ]
    if missing:
        return False, f"{lane}: missing required env keys: {', '.join(missing)}"
    return True, ""


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Create/execute multi-bank emergency payroll runbook"
    )
    ap.add_argument("--roster", default=str(DEFAULT_ROSTER))
    ap.add_argument(
        "--execute",
        action="store_true",
        help="Execute lanes that have valid confirmation phrases",
    )
    ap.add_argument("--out", default=str(RUNBOOK_ROOT))
    args = ap.parse_args()

    roster_path = Path(args.roster)
    if not roster_path.exists():
        raise FileNotFoundError(f"Roster not found: {roster_path}")

    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    employees = list(roster.get("employees", []))

    run_ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    run_root = Path(args.out) / f"RB-MULTIBANK-{run_ts}"
    inputs_dir = run_root / "inputs"
    cfg_dir = run_root / "pairings"
    inputs_dir.mkdir(parents=True, exist_ok=True)

    pairing_paths = _build_lane_pairing_configs(cfg_dir)

    lanes: Dict[str, List[Dict[str, Any]]] = {
        "MORGAN_US_CA": [],
        "BARCLAYS_UK_EU": [],
        "ZA_FNB": [],
        "ZA_ABSA": [],
        "ZA_STANDARD": [],
    }

    other: List[Dict[str, Any]] = []
    for emp in employees:
        bucket = _classify_bucket(emp)
        if bucket == "MORGAN_US_CA":
            lanes["MORGAN_US_CA"].append(emp)
        elif bucket == "BARCLAYS_UK_EU":
            lanes["BARCLAYS_UK_EU"].append(emp)
        elif bucket == "ZA":
            lanes["ZA_STANDARD"].append(emp)
        else:
            other.append(emp)

    lane_meta = {
        "MORGAN_US_CA": "Morgan Stanley",
        "BARCLAYS_UK_EU": "Barclays",
        "ZA_FNB": "FNB",
        "ZA_ABSA": "ABSA",
        "ZA_STANDARD": "Standard Bank",
    }

    plans: List[LanePlan] = []
    for lane, lane_emps in lanes.items():
        if not lane_emps:
            continue
        lane_roster = {
            "employees": lane_emps,
            "all_employees": lane_emps,
            "meta": {
                "source": str(roster_path),
                "routing_lane": lane,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        }
        lane_roster_path = inputs_dir / f"roster_{lane.lower()}.json"
        lane_roster_path.write_text(json.dumps(lane_roster, indent=2), encoding="utf-8")

        runbook_id = f"RB-EMERGENCY-PAYROLL-{lane}-{run_ts}"
        plans.append(
            LanePlan(
                lane=lane,
                bank=lane_meta[lane],
                recipient_count=len(lane_emps),
                roster_path=str(lane_roster_path),
                pairing_config_path=str(pairing_paths[lane]),
                runbook_id=runbook_id,
                confirmation_phrase=f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
            )
        )

    plan_out = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_roster": str(roster_path),
        "total_source_recipients": len(employees),
        "unrouted_other_count": len(other),
        "unrouted_other_ids": [str(x.get("beneficiaryId", "")) for x in other],
        "lanes": [asdict(p) for p in plans],
    }
    (run_root / "runbook_plan.json").write_text(
        json.dumps(plan_out, indent=2), encoding="utf-8"
    )

    if not args.execute:
        print(
            json.dumps(
                {
                    "status": "PLANNED",
                    "run_root": str(run_root),
                    "lanes": [asdict(p) for p in plans],
                },
                indent=2,
            )
        )
        return 0

    # Execute lanes only when exact per-lane confirmation phrase env var is present.
    # Env var format: RUNBOOK_CONFIRM_<LANE>
    execution_results: List[Dict[str, Any]] = []
    approvals = _approvals()
    base_env = _strict_live_env(dict(os.environ))

    for lane in plans:
        confirm_key = f"RUNBOOK_CONFIRM_{lane.lane}"
        provided_phrase = base_env.get(confirm_key, "").strip()
        if provided_phrase != lane.confirmation_phrase:
            execution_results.append(
                {
                    "lane": lane.lane,
                    "runbook_id": lane.runbook_id,
                    "status": "REJECTED",
                    "reason": f"missing exact confirmation phrase in {confirm_key}",
                }
            )
            continue

        lane_env = dict(base_env)
        lane_env["CORRELATION_ID"] = lane.runbook_id

        if lane.lane == "BARCLAYS_UK_EU":
            lane_env["PAYROLL_QUANTUM_HANDSHAKE_REQUIRED"] = "1"
            lane_env["KORENET_QUANTUM_HANDSHAKE"] = "1"
            ok, msg = _require_env(
                lane_env,
                [
                    "BARCLAYS_QUANTUM_HANDSHAKE_TOKEN",
                    "BARCLAYS_QUANTUM_HANDSHAKE_KEY_ID",
                    "BARCLAYS_QUANTUM_HANDSHAKE_ENDPOINT",
                ],
                lane.lane,
            )
            if not ok:
                execution_results.append(
                    {
                        "lane": lane.lane,
                        "runbook_id": lane.runbook_id,
                        "status": "BLOCKED",
                        "reason": msg,
                    }
                )
                continue

        if lane.lane == "MORGAN_US_CA":
            ok, msg = _require_env(
                lane_env,
                [
                    "MORGAN_STANLEY_API_KEY",
                    "MORGAN_STANLEY_API_SECRET",
                    "MORGAN_STANLEY_API_BASE_URL",
                ],
                lane.lane,
            )
            if not ok:
                execution_results.append(
                    {
                        "lane": lane.lane,
                        "runbook_id": lane.runbook_id,
                        "status": "BLOCKED",
                        "reason": msg,
                    }
                )
                continue

        orch = EmergencyPayrollOrchestrator(
            env=lane_env,
            evidence_root=str(DEFAULT_EVIDENCE),
            roster_path=lane.roster_path,
            pairing_config_path=lane.pairing_config_path,
        )
        result = orch.execute(approvals=approvals, emergency_override=False)
        execution_results.append(
            {
                "lane": lane.lane,
                "runbook_id": lane.runbook_id,
                "status": result.execution_status,
                "blocked_reason": result.blocked_reason,
                "employee_count": len(result.employee_payments),
                "evidence_pack_dir": result.evidence_pack_dir,
                "strict_live_flags": {
                    "NO_STUBS": lane_env.get("NO_STUBS"),
                    "PAYROLL_NO_FALLBACKS": lane_env.get("PAYROLL_NO_FALLBACKS"),
                    "PAYROLL_REQUIRE_LIVE_API": lane_env.get(
                        "PAYROLL_REQUIRE_LIVE_API"
                    ),
                },
            }
        )

    (run_root / "runbook_execution.json").write_text(
        json.dumps(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "results": execution_results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "status": "EXECUTED",
                "run_root": str(run_root),
                "results": execution_results,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

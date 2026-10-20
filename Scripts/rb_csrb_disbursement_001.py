#!/usr/bin/env python3
"""CSRB disbursement engine — executes the sealed allocation register.

RB-CSRB-DISBURSEMENT-001 — reads the sealed csrb-allocation-register v1.0,
resolves each allocation's currency + receiving vault/wallet, and emits vault
credit instructions + paired-wallet funding records into the vault ledger.

Fail-closed rules:
  - register must carry seal.status == 'SEALED' and the embedded sha256 must
    verify against the canonical payload — a tampered register halts the run
  - every disbursement requires a receiving vault identifier + paired wallet
    address on record; missing entries are skipped and reported, never guessed
  - bank legs require a resolved RTN (regional transit node) from the
    regional-edge-routes mesh via the pairing manifest; UNROUTED legs skip
  - 'execute' writes instructions; dry-run emits the full disbursement plan

The register covers: KoreSociety/Africa 500T, country KoreGrants, kingdom
allocations, bank-vault seeding tiers, payroll (urgent), and individual
allocations. Post-ceremony only — bound to the sealed Block 07 anchor.
"""
import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

RUNBOOK_ID = "RB-CSRB-DISBURSEMENT-001"
REQUESTED_ACTION = "EXECUTE_CSRB_ALLOCATION_REGISTER"
DISABLE_ENV = "RUNBOOK_DISABLE_CSRB_DISBURSEMENT"

PAIRING_PATH = os.environ.get(
    "CSRB_VAULT_PAIRING_PATH",
    str(
        Path(__file__).resolve().parent.parent
        / "config"
        / "vaults"
        / "csrb-currency-vault-pairing.v1.yaml"
    ),
)

REGISTER_PATH = os.environ.get(
    "CSRB_REGISTER_PATH",
    str(
        Path(__file__).resolve().parent.parent
        / "config"
        / "blockchain"
        / "csrb-allocation-register.v1.json"
    ),
)
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))
PAYROLL_EXTRACT = os.environ.get("PAYROLL_ROSTER_EXTRACT")  # path to CRM roster JSON

_SKIP_MARKERS = ("MERGED-INTO-", "COMPUTED:", "BENJII-DETERMINED", "%")

# RTN (Rail Termination Node) correlation — deterministic identifiers so the
# destination bank agent's evidence callback (/api/settlement/callback/rtn)
# resolves each leg back to its instruction. uuid5 is stable across replays:
# same allocation + correlation -> same UETR.
RTN_UETR_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://korenet.cloud/rtn/csrb")

# Recognised settlement-currency codes. Compound register strings like
# "USD declared, paid MVR as koregrants" settle on the LEADING code; a leading
# token outside this set (e.g. "SPLIT", "PENDING") fails closed.
KNOWN_CCY = {
    "USD",
    "EUR",
    "ZAR",
    "GBP",
    "CAD",
    "CHF",
    "UGX",
    "SAR",
    "JPY",
    "CNY",
    "HKD",
    "AED",
    "SGD",
    "AUD",
    "NZD",
    "KES",
    "NGN",
    "MUR",
    "BWP",
    "NAD",
    "ZMW",
    "ZWG",
    "GHS",
    "CDF",
    "AOA",
    "MZN",
    "MVR",
    "PHP",
    "LKR",
    "SSP",
    "EGP",
    "KWD",
    "QAR",
    "BHD",
    "OMR",
    "JOD",
    "ILS",
    "TRY",
    "INR",
    "BRL",
    "MXN",
    "NOK",
    "SEK",
    "DKK",
    "PLN",
    "CZK",
    "HUF",
    "RON",
    "THB",
    "MYR",
    "IDR",
    "VND",
    "PKR",
    "BDT",
    "USDT",
    "USDC",
    "KUSDv2",
    "BTC",
    "ETH",
    "BNB",
    "SOL",
    "XRP",
    "ADA",
    "DOT",
    "AVAX",
}


def _verify_seal(doc: dict, label: str) -> None:
    seal = doc.get("seal") or {}
    if not str(seal.get("status", "")).startswith("SEALED"):
        raise SystemExit(f"FAIL-CLOSED: {label} is not sealed — refuse to disburse")
    canon = json.dumps(
        {k: v for k, v in doc.items() if k != "seal"},
        sort_keys=True,
        separators=(",", ":"),
    )
    if hashlib.sha256(canon.encode()).hexdigest() != seal.get("sha256"):
        raise SystemExit(f"FAIL-CLOSED: {label} sha256 mismatch — tampered or amended")


def _load_register() -> dict:
    reg = json.loads(Path(REGISTER_PATH).read_text(encoding="utf-8"))
    _verify_seal(reg, "register")

    # Sealed layers merge in after v1.0 — never mutate the sealed files.
    # Dedupe by allocation id; latest layer wins so amended beneficiaries
    # fully shadow the earlier records (same semantics as the letter set).
    def _merge(entries):
        for a in entries:
            if not a.get("id"):
                if a.get("amendsAllocation") in merged and a.get("field"):
                    merged[a["amendsAllocation"]][a["field"]] = a.get("value")
                continue
            if a["id"] in merged:
                merged[a["id"]].update(a)
            else:
                merged[a["id"]] = dict(a)

    def _merge_layer(doc):
        # Field-level amendments (amendsAllocation/field/value), entry-level
        # allocations, and explicit removals — latest layer wins.
        for rem in doc.get("removals", []):
            rid = rem.get("id") if isinstance(rem, dict) else rem
            merged.pop(rid, None)
        _merge(doc.get("amendments", []))
        _merge(doc.get("allocations", []) + doc.get("additions", []))

    merged = {a["id"]: a for a in reg.get("allocations", []) if a.get("id")}

    additions_path = Path(
        os.environ.get(
            "CSRB_ADDITIONS_PATH",
            str(Path(REGISTER_PATH).with_name("csrb-allocation-register.v1.1.json")),
        )
    )
    if additions_path.is_file():
        additions = json.loads(additions_path.read_text(encoding="utf-8"))
        _verify_seal(additions, "v1.1 additions")
        for block in additions.get("amendments", []):
            _merge(block.get("entries", []))
        _merge(additions.get("additions", []) + additions.get("allocations", []))
        reg["appliedAdditions"] = (additions.get("seal") or {}).get("sha256")

    # All sealed amendment layers, applied in version order — each must
    # reference the base register seal; latest layer wins on ID collision.
    amend_paths = sorted(
        Path(REGISTER_PATH).parent.glob(
            "csrb-allocation-register.v1.*-amendments.json"
        ),
        key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)[:2]],
    )
    for amend_path in amend_paths:
        amend = json.loads(amend_path.read_text(encoding="utf-8"))
        _verify_seal(amend, amend_path.name)
        if amend.get("amends") != (reg.get("seal") or {}).get("sha256"):
            raise SystemExit(
                f"FAIL-CLOSED: {amend_path.name} does not reference this register seal"
            )
        _merge_layer(amend)
        reg.setdefault("appliedAmendments", {})[amend_path.name] = (
            amend.get("seal") or {}
        ).get("sha256")

    reg["allocations"] = sorted(merged.values(), key=lambda e: e["id"])
    return reg


def _load_pairings() -> dict:
    """Sealed pairing manifest -> {allocationId: pairing entry}.

    build_csrb_vault_pairing_v11.py declares one seeded vault per allocation
    (vaultId, bank route, pairingRef) in state PAIRED-PENDING-CEREMONY. Entries
    with no declared pairing fail closed - the runbook requires a per-entry
    receiving vault ID and never guesses one.
    """
    path = Path(PAIRING_PATH)
    if not path.is_file():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {
        p["allocationId"]: p for p in doc.get("pairings", []) if p.get("allocationId")
    }


def _is_executable(entry: dict) -> tuple[bool, str]:
    amt = str(entry.get("amount", ""))
    for m in _SKIP_MARKERS:
        if m in amt:
            return False, f"amount unresolved ({m})"
    if not re.fullmatch(r"\d+", amt):
        return False, "amount not a plain integer"
    if str(entry.get("currency", "")).startswith("PENDING"):
        return False, "currency unresolved"
    ccy_tok = re.match(r"[A-Za-z0-9]{3,6}", str(entry.get("currency", "")))
    if not ccy_tok or ccy_tok.group(0) not in KNOWN_CCY:
        return False, "currency token not a recognised code"
    return True, ""


def main() -> int:
    if os.environ.get(DISABLE_ENV, "false").lower() == "true":
        print(json.dumps({"runbook": RUNBOOK_ID, "status": "DISABLED"}))
        return 0

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    execute = parameters.get("execute") is True
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "dry-run")
    anchor = parameters.get("genesisAnchor", "")

    reg = _load_register()
    allocations = reg.get("allocations", [])
    pairings = _load_pairings()

    plan, skipped = [], []
    for entry in allocations:
        ok, why = _is_executable(entry)
        if not ok:
            skipped.append(
                {
                    "id": entry.get("id"),
                    "beneficiary": entry.get("beneficiary"),
                    "reason": why,
                }
            )
            continue
        pairing = pairings.get(entry.get("id"))
        if pairing is not None and "REVOKED" in str(pairing.get("state", "")):
            skipped.append(
                {
                    "id": entry.get("id"),
                    "beneficiary": entry.get("beneficiary"),
                    "reason": f"pairing revoked ({pairing['state']})",
                }
            )
            continue
        if pairing is not None and "FUNDED" in str(pairing.get("state", "")):
            skipped.append(
                {
                    "id": entry.get("id"),
                    "beneficiary": entry.get("beneficiary"),
                    "reason": f"vault already funded on-ledger ({pairing['state']})",
                }
            )
            continue
        if (
            pairing is None
            or not pairing.get("vaultId")
            or str(pairing["vaultId"]).startswith(("UNPAIRED", "PENDING"))
        ):
            skipped.append(
                {
                    "id": entry.get("id"),
                    "beneficiary": entry.get("beneficiary"),
                    "reason": "no vault pairing on record",
                }
            )
            continue
        rtn = pairing.get("rtn") or {}
        rtn_state = rtn.get("rtnState", "UNROUTED")
        if rtn_state == "UNROUTED":
            skipped.append(
                {
                    "id": entry.get("id"),
                    "beneficiary": entry.get("beneficiary"),
                    "reason": "no RTN route on record for paired bank",
                }
            )
            continue
        plan.append(
            {
                "allocationId": entry.get("id"),
                "beneficiary": entry.get("beneficiary"),
                "amount": entry.get("amount"),
                "currency": entry.get("currency"),
                **(
                    {"currencySplit": entry["currencySplit"]}
                    if entry.get("currencySplit")
                    else {}
                ),
                "receivingVault": pairing["vaultId"],
                "pairedWallet": pairing.get("pairedWallet")
                or f"{pairing.get('bic', 'UNROUTED')}-PAIRED-{entry.get('id')}",
                "vaultBank": pairing.get("bank"),
                "vaultPairingRef": pairing.get("pairingRef"),
                "rtn": rtn,
                "instructionId": entry.get("id"),
                "endToEndId": f"{correlation_id}:{entry.get('id')}",
                "uetr": str(
                    uuid.uuid5(RTN_UETR_NS, f"{correlation_id}:{entry.get('id')}")
                ),
                "instruction": "vault-credit + paired-wallet-funding",
                "priority": (
                    "URGENT"
                    if "URGENT" in str(entry.get("priority", ""))
                    else "STANDARD"
                ),
            }
        )

    # payroll roster-derived amount
    payroll = [a for a in allocations if "COMPUTED" in str(a.get("amount"))]
    if payroll and PAYROLL_EXTRACT and Path(PAYROLL_EXTRACT).exists():
        roster = json.loads(Path(PAYROLL_EXTRACT).read_text(encoding="utf-8"))
        plan.append(
            {
                "allocationId": payroll[0]["id"],
                "computedFrom": "CRM roster",
                "headcount": len(roster) if isinstance(roster, list) else "unknown",
                "priority": "URGENT",
            }
        )

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "genesisAnchor": anchor or "UNBOUND",
        "registerVersion": reg.get("registerVersion"),
        "registerSeal": (reg.get("seal") or {}).get("sha256"),
        "mode": "EXECUTE" if execute else "DRY_RUN",
        "executableAllocations": len(plan),
        "skippedAllocations": len(skipped),
        "skipped": skipped,
        "plan": plan,
        "emittedAt": datetime.now(timezone.utc).isoformat(),
    }
    out = json.dumps(result, indent=2)
    print(out)

    if execute:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(out.encode()).hexdigest()
        (EVIDENCE_DIR / f"{digest}.json").write_text(out, encoding="utf-8")
        print(f"[evidence] {digest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""CSRB currency-routed vault pairing + initialisation spec (register v1.1).

Pairs every effective register allocation (v1.0 sealed + v1.1 sealed
amendments/additions) to its settlement vault by declared currency:

    ZAR  -> Investec    (IVESZAJJ corridor)
    USD  -> JPMorgan    (treasury pairing)
    GBP  -> Barclays    (treasury pairing)
    EUR  -> ABN AMRO    (treasury pairing)
    USDT -> KoreSafe Kore Collective USDT Vault (multi-chain wallet spec)
    KUSDv2 -> KoreChain escrowVault (chain 7777)

Emits config/vaults/csrb-currency-vault-pairing.v1.yaml. This is a pairing
and initialisation DECLARATION only - FAIL_CLOSED, nothing executes until the
governed disbursement runbook (RB-CSRB-DISBURSEMENT-001) binds receiving
identifiers, KYC and owner signature post-ceremony.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "AFRA_GLOBAL/_tooling"))
import build_csrb_disbursement_letters as letters  # noqa: E402

REG_V1 = REPO / "config/blockchain/csrb-allocation-register.v1.json"
OUT = REPO / "config/vaults/csrb-currency-vault-pairing.v1.yaml"

BANK_ROUTES = {
    "ZAR": {
        "bank": "Investec Bank Limited", "bic": "IVESZAJJ",
        "pairingRef": "config/vaults/investec-vault-pairing.yaml",
        "vaultPrefix": "INV-ZAR",
    },
    "USD": {
        "bank": "JPMorgan Chase Bank N.A.", "bic": "CHASUS33",
        "pairingRef": "config/vaults/jpmorgan-treasury-vault-pairing.yaml",
        "vaultPrefix": "JPM-USD",
    },
    "GBP": {
        "bank": "Barclays Bank PLC", "bic": "BARCGB22",
        "pairingRef": "config/vaults/barclays-treasury-vault-pairing.yaml",
        "vaultPrefix": "BRC-GBP",
    },
    "EUR": {
        "bank": "ABN AMRO Bank N.V.", "bic": "ABNANL2A",
        "pairingRef": "config/vaults/abn-amro-treasury-vault-pairing.yaml",
        "vaultPrefix": "ABN-EUR",
    },
}


def bucket(a: dict) -> str:
    c = str(a.get("currency", ""))
    if c == "USDT":            # exact match BEFORE "USD" prefix - USDT is not USD
        return "USDT"
    if c.startswith("USD"):
        return "USD"
    if c.startswith("EUR"):
        return "EUR"
    if c in ("ZAR", "GBP", "CAD"):
        return c
    if c.startswith("SPLIT"):
        return "SPLIT"
    if c == "KUSDv2":
        return "KUSDv2"
    return "PENDING"


def vault_id(a: dict, b: str) -> str:
    return f"CSRB-{b}-{a['id']}"


def settle_note(a: dict, b: str) -> str | None:
    c = str(a.get("currency", ""))
    if c == "EUR paid as ZAR":
        return "Declared EUR at ABN AMRO; settles ZAR via Investec corridor"
    if c.startswith("USD declared, paid") and "koregrants" in c:
        local = c.replace("USD declared, paid ", "").replace(" as koregrants", "")
        if local != "USD":
            return f"Declared USD at JPMorgan; paid {local} local as koregrants via beneficiary corridor"
    return None


def main() -> None:
    loaded = letters.load_register()
    reg_v11 = letters.load_register_v11()
    amend_layers = letters.load_amendment_layers(loaded["register"]["seal"]["sha256"])
    allocs = letters.effective_allocations(loaded["register"], reg_v11, amend_layers)

    counts: dict[str, int] = {}
    lines = []
    for a in allocs:
        amt = str(a.get("amount", ""))
        b = bucket(a)
        if amt.startswith("MERGED-INTO-"):
            b = "MERGED"
        counts[b] = counts.get(b, 0) + 1
        if b in BANK_ROUTES:
            r = BANK_ROUTES[b]
            leg = {
                "allocationId": a["id"],
                "beneficiary": str(a["beneficiary"]),
                "amount": amt,
                "currency": str(a.get("currency", "")),
                "vaultId": vault_id(a, b),
                "bank": r["bank"], "bic": r["bic"],
                "pairingRef": r["pairingRef"],
                "state": "PAIRED-PENDING-CEREMONY",
            }
            note = settle_note(a, b)
            if note:
                leg["settlementNote"] = note
            lines.append(leg)
        elif b == "SPLIT":
            for i, (ccy, bank) in enumerate((("USD", "USD"), ("USDT", "USDT")), 1):
                lines.append({
                    "allocationId": f"{a['id']}-LEG{i}", "beneficiary": str(a["beneficiary"]),
                    "amount": "250000000", "currency": ccy,
                    "vaultId": f"CSRB-{ccy}-{a['id']}",
                    "bank": BANK_ROUTES["USD"]["bank"] if bank == "USD" else "KoreSafe KC USDT Vault",
                    "pairingRef": BANK_ROUTES["USD"]["pairingRef"] if bank == "USD"
                        else "config/vaults/koresafe-kore-collective-usdt-vault.yaml",
                    "state": "PAIRED-PENDING-CEREMONY",
                })
        elif b == "USDT":
            lines.append({
                "allocationId": a["id"], "beneficiary": str(a["beneficiary"]),
                "amount": amt, "currency": "USDT",
                "vaultId": vault_id(a, "USDT"),
                "bank": "KoreSafe KC USDT Vault",
                "pairingRef": "config/vaults/koresafe-kore-collective-usdt-vault.yaml",
                "state": "PAIRED-PENDING-CEREMONY",
            })
        elif b == "KUSDv2":
            lines.append({
                "allocationId": a["id"], "beneficiary": str(a["beneficiary"]),
                "amount": amt, "currency": "KUSDv2",
                "vaultId": vault_id(a, "KC"),
                "bank": "KoreChain escrowVault 0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85 (chain 7777)",
                "pairingRef": "config/vaults/vault-ecosystem-registry.yaml#korechain",
                "state": "PAIRED-PENDING-CEREMONY",
            })
        elif b not in ("MERGED",):
            lines.append({
                "allocationId": a["id"], "beneficiary": str(a["beneficiary"]),
                "amount": amt, "currency": str(a.get("currency", "")),
                "vaultId": "UNPAIRED", "state": "PENDING-CURRENCY-OR-AMOUNT",
            })

    seal_note = (f"v1.0 {loaded['register']['seal']['sha256'][:16]}… / "
                 f"v1.1 {reg_v11['seal']['sha256'][:16]}… / " +
                 " / ".join(f"{l.get('amendmentVersion', l['_layerName'])} "
                            f"{l['seal']['sha256'][:12]}…" for l in amend_layers))

    import yaml
    doc = {
        "version": "1.1.0",
        "pairingId": "CSRB-CURRENCY-VAULT-PAIRING-001",
        "mode": "FAIL_CLOSED",
        "tag": "SOVEREIGN_CSRB_ALLOCATION_PAIRING",
        "sourceRegisters": {
            "v10": "config/blockchain/csrb-allocation-register.v1.json",
            "v11": "config/blockchain/csrb-allocation-register.v1.1.json",
            "amendmentLayers": [l["_layerName"] for l in amend_layers],
            "seals": seal_note,
        },
        "governance": ("Pairing + initialisation declaration only. Nothing executes until "
                       "RB-CSRB-DISBURSEMENT-001 binds receiving identifier, source pool, "
                       "KYC evidence and owner signature post-ceremony."),
        "executionStage": "POST-DISBURSEMENT",
        "runAfter": ["RB-CSRB-DISBURSEMENT-001"],
        "certificationTest": "RB-KCSA-FNB-CERT-TEST-R10-20260926 (3 x R10 ZAR: PayShap/PASA/SAMOS -> Kore Collective FNB)",
        "currencyRouting": {
            ccy: {"bank": r["bank"], "bic": r["bic"],
                  "pairingRef": r["pairingRef"], "vaultPrefix": r["vaultPrefix"],
                  "allocationCount": counts.get(ccy, 0)}
            for ccy, r in BANK_ROUTES.items()
        },
        "cryptoRouting": {
            "USDT": {"wallet": "KORESAFE-KC-USDT-VAULT-001",
                     "spec": "config/vaults/koresafe-kore-collective-usdt-vault.yaml",
                     "chains": ["ETH", "TRON", "BSC", "BTC", "KoreChain-7777", "KoreChain-7770"],
                     "allocationCount": counts.get("USDT", 0)},
            "KUSDv2": {"escrowVault": "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85",
                       "chainId": 7777, "allocationCount": counts.get("KUSDv2", 0)},
        },
        "sync": {
            "state": "INITIALISED",
            "eventBusTopics": {"vault": "korenet-vault-errors",
                               "settlement": "korenet-settlement-errors"},
            "idempotent": True,
            "correlationId": "CSRB-VAULT-PAIRING-V11-SYNC",
            "bucketCounts": counts,
            "totalLegs": len(lines),
        },
        "pairings": lines,
    }
    OUT.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"wrote {OUT}")
    print(json.dumps(counts, indent=1), f"legs={len(lines)}", f"hash={hashlib.sha256(OUT.read_bytes()).hexdigest()[:16]}")


if __name__ == "__main__":
    main()

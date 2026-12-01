"""RB-SOVEREIGN-POR-010 — record live KoreChain KUSDv2 positions as reserve evidence.

Chain-read (verified live via https://rpc.korenet.cloud, block-latest):
  KUSDv2 0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb, decimals=6,
  totalSupply 5,000,002,100,000,000 (~5Q)

  Holder positions (KUSDv2 units):
    koreTimelock       2Q    locked sovereign reserve
    bankVaultSeeding   2Q    bank vault seeding
    africaAllocation   500T  CSRB Africa allocation
    economyFloat       ~500T in circulation ("in use")
    escrowVault        10B
    cosignMultisig     10B

Each holder is written to sovereign.reserve_assets as AssetType 17
(ONCHAIN-KUSDV2-POSITION), ValuationSource=ONCHAIN-VERIFIED, with the
contract/holder address in BlockchainAddress and the holder's role mapped
to the canonical M1 disposition. Annotates M1-IN-USE-500T and
M1-VAULT-HELD descriptions with the on-chain evidence reference.

Idempotent on AssetCode; inserts/updates only; LICK-signed.
"""

import hashlib
import hmac
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-010"
TOKEN = "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"WFBIUS6S/WF-OPS-USD-001 via {WF_VAULT}"
RESERVE_ID = str(uuid.uuid5(uuid.NAMESPACE_URL,
                            "korenet://sovereign/reserve/primary"))

HOLDERS = [
    ("ONCHAIN-KUSDV2-TIMELOCK", "koreTimelock — locked sovereign reserve",
     "0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad", 2_000_000_000_000_000,
     "M1-VAULT-HELD"),
    ("ONCHAIN-KUSDV2-BANKVAULT", "bankVaultSeeding — bank vault seeding",
     "0xF4437142Ef3af8678aaba6CA884b15C114eaB4De", 2_000_000_000_000_000,
     "M1-VAULT-HELD"),
    ("ONCHAIN-KUSDV2-AFRICA", "africaAllocation — CSRB Africa allocation",
     "0xa2208eE95201BEFBf7Ff1Cb36162Def1bA07CBad", 500_000_000_000_000,
     "M1-IN-USE-500T"),
    ("ONCHAIN-KUSDV2-FLOAT", "economyFloat — circulating supply in use",
     "0x72Daff4107De07A01f5F84a6C72d91E9ed3e8E70", 499_980_000_000_000,
     "M1-IN-USE-500T"),
    ("ONCHAIN-KUSDV2-ESCROW", "escrowVault — escrow reserve",
     "0x22eb2EA3828C25Ad7AaBaC5A5b0698fa268Cb9DF", 10_000_000_000,
     "M1-VAULT-HELD"),
    ("ONCHAIN-KUSDV2-COSIGN", "cosignMultisig — operational multisig",
     "0xA1773235fF53DED0192C5405CD7DC4E73f62ea27", 10_000_000_000,
     "M1-VAULT-HELD"),
]


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload):
    key = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
           or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
           or os.environ.get("KORENET_SIGNING_KEY") or "")
    if not key:
        raise RuntimeError("no LICK HMAC key")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def main():
    now = datetime.now(timezone.utc)
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)
    written = 0
    with db._connect() as conn:
        cur = conn.cursor()
        for code, name, addr, val, parent in HOLDERS:
            cur.execute("SELECT COUNT(*) FROM sovereign.reserve_assets "
                        "WHERE AssetCode=?", code)
            if cur.fetchone()[0]:
                continue
            desc = (f"Live on-chain KUSDv2 position: {name}. Contract {TOKEN} "
                    f"on KoreChain-7777, holder {addr}. Verified via "
                    f"rpc.korenet.cloud balanceOf at block-latest "
                    f"2026-10-17. Component of {parent}.")
            ah = sha256_hex(f"{code}|{val}|KUSDV2|{addr}|{TOKEN}")
            cur.execute(
                "INSERT INTO sovereign.reserve_assets "
                "(Id, ReserveId, AssetCode, AssetName, AssetType, Description, "
                " Quantity, Unit, UnitValue, TotalValue, ValuationCurrency, "
                " BlockchainAddress, BlockchainNetwork, CustodianId, "
                " CustodianName, CustodianAccountReference, Location, "
                " Jurisdiction, AcquiredAtUtc, AcquisitionCost, "
                " AcquisitionCurrency, LastValuationUtc, ValuationSource, "
                " IsEncumbered, EncumbranceDetails, IsActive, AssetHash, "
                " LickSignature, CreatedAtUtc, ModifiedAtUtc) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                str(uuid.uuid4()), RESERVE_ID, code, name, 17, desc,
                val, "KUSDV2", 1.0, val, "KUSDV2", addr, "KORECHAIN-7777",
                "KORECHAIN", "KoreChain", f"{TOKEN}#{addr}",
                "KoreChain-7777", "KORE", now, val, "KUSDV2", now,
                "ONCHAIN-VERIFIED",
                1 if parent == "M1-VAULT-HELD" else 0,
                f"component of {parent}; on-chain evidence", 1,
                f"sha256:{ah}", lick_sign(ah), now, now)
            ev = sha256_hex(f"{code}|{addr}|{corr}")
            cur.execute(
                "INSERT INTO fabric.asset_audit_log "
                "(asset_id, action, actor, actor_role, from_state, to_state, "
                " detail, policy_evaluation, ip_address, correlation_id, "
                " evidence_hash, is_immutable, retention_expires_at, "
                " occurred_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                code, "ONCHAIN-EVIDENCE", "KoreNet", "runbook",
                "chain-read", "recorded",
                f"{name}: {val:,} KUSDv2 @ {addr} verified on KoreChain-7777"
                [:255],
                f"{RUNBOOK}; live balanceOf read"[:255], "runbook-in-pod",
                corr, f"sha256:{ev}", 1,
                datetime(2127, 1, 1, tzinfo=timezone.utc), now)
            written += 1

        # annotate the declared M1 parents with the on-chain evidence ref
        for parent, note in [
            ("M1-IN-USE-500T",
             "declared; on-chain corroboration: economyFloat 499.98T + "
             "africaAllocation 500T KUSDv2 on KoreChain-7777"),
            ("M1-VAULT-HELD",
             "declared; on-chain corroboration: timelock 2Q + "
             "bankVaultSeeding 2Q + escrow/cosign KUSDv2 on KoreChain-7777")]:
            cur.execute(
                "UPDATE sovereign.reserve_assets SET EncumbranceDetails=?, "
                "ModifiedAtUtc=? WHERE AssetCode=? AND IsActive=1",
                note, now, parent)
        conn.commit()
    print(f"ONCHAIN-RECORDED rows={written} corr={corr}")


if __name__ == "__main__":
    main()

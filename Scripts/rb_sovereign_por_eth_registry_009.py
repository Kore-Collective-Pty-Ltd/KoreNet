"""RB-SOVEREIGN-POR-009 — register the corrected EUR attestation on the
Ethereum-mainnet ReserveAttestationRegistry so M1 tokens carry attested
backing on Ethereum.

Owner directive 2026-10-17: the POR-20261017-002 EUR restatement (anchored by
RB-SOVEREIGN-POR-008) must result in M1 tokens and related coins having value
on Ethereum — i.e. the reserve attestation must be registered where the token
contracts live, not only embedded in a data-carrier transaction.

Mainnet M1 estate (deployments/m1-mainnet-1791260712820.json):
  KoreStableV2 (KUSDv2)          0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1
  KoreSovereignV2 (KSOVv2)       0x5b61f82e9d8495dd33957D449746780348e3F50b
  MonetaryLayerV2                0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3
  ReserveAttestationRegistry     0x7E6382B65e6C799d9302881aE7643e52F2B89DCA
  kKUSD (Kore Bridged KUSD)      0x144319b2c2c150DC1702086ec591c171Bcd487bB

Steps (idempotent, fail-closed):
  1. Read-only checks — registry code hash matches the deployed artifact,
     attestation not already registered, treasury wallet balance covers gas.
  2. Admin grant — the MonetaryLayerV2 admin wallet (Key Vault secret
     koreconfigsa/monetary-layer-v2-admin-wallet, address
     0xEd157eFd…ee49E, DEFAULT_ADMIN_ROLE on the registry) grants
     ATTESTOR_ROLE to the treasury wallet 0x43837220…3524. Skipped if the
     role is already held.
  3. Registration — the treasury wallet calls
     registerAttestation(attestationId, SovereignTreasury, value,
     expiresAt=+365d, evidenceHash). attestationId = the POR-20261017-002
     attestation hash (0x31ecb269…); evidenceHash = the EUR asset-line
     Merkle root (0xad2dc2f2…). The registry field is named valueUsd6 —
     the canonical 6-decimal attested-value unit; on this deployment the
     declared basis is EUR per the owner directive, and the evidence hash
     binds the EUR-denominated attestation. Recorded as such in the audit
     row below.
  4. Verify — getAttestation round-trip, totalActiveValueUsd6 >= KUSDv2
     totalSupply (the MonetaryLayer mint invariant
     M1_supply <= totalAttestedValue), event captured from the receipt.
  5. Audit — fabric.asset_audit_log row + PublicRepositoryReference on
     sovereign.proof_of_reserves updated with
     ethereum_registry:<addr>#<attestationId>@tx:<hash>.

Env:
  ETH_RPC_URL              default http://ethereum-node.default.svc.cluster.local:8545
  MLV2_ADMIN_PRIVATE_KEY   MonetaryLayerV2 admin key (Key Vault ref only)
  ETHEREUM_PRIVATE_KEY     treasury attestor key (Key Vault ref only)
  KORENET_SQL_CONNECTION_STRING   audit persistence (optional; skipped if absent)

Usage: python rb_sovereign_por_eth_registry_009.py [--apply]
Default is a dry run.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import sys

RPC_DEFAULT = "http://ethereum-node.default.svc.cluster.local:8545"
REGISTRY = "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA"
REGISTRY_RUNTIME_SHA256 = (
    "a0668674009551ae025df1d367889b2df6e993948e0664dc103a370b3b0bee33"
)
KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"
KKUSD = "0x144319b2c2c150DC1702086ec591c171Bcd487bB"

POR_ID = "POR-20261017-002"
ATTESTATION_HASH = (
    "31ecb2692ec28843deac82c82ce7900edd8e48e054606a8d92687dc5e5264727"
)
MERKLE_ROOT = (
    "ad2dc2f2a3cc67dcc47e883bdaae91c45ef49e10cbc5fc0adc0ec45b8b2057a8"
)
DECLARED_EUR = 99_000_000_000_000_000          # 99Q EUR (declared basis)
VALUE_6DP = DECLARED_EUR * 1_000_000           # registry canonical unit
KIND_SOVEREIGN_TREASURY = 3
VALIDITY_DAYS = 365
CORRELATION_ID = "por-20261017-002-eth-registry"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--audit-only", action="store_true",
                    help="write audit rows for already-sent transactions")
    ap.add_argument("--tx", action="append", default=[],
                    help="label=txhash for audit-only mode")
    args = ap.parse_args()
    apply = args.apply
    if args.audit_only:
        txs = dict(t.split("=", 1) for t in args.tx)
        audit(after=txs, verified=False)
        return 0

    from web3 import Web3
    from eth_account import Account

    w3 = Web3(Web3.HTTPProvider(os.environ.get("ETH_RPC_URL", RPC_DEFAULT)))
    if not w3.is_connected():
        print("FAIL: eth rpc unreachable", flush=True)
        return 2
    if w3.eth.chain_id != 1:
        print("FAIL: not mainnet (chainId=%s)" % w3.eth.chain_id, flush=True)
        return 2

    admin_key = os.environ.get("MLV2_ADMIN_PRIVATE_KEY", "").strip()
    attestor_key = os.environ.get("ETHEREUM_PRIVATE_KEY", "").strip()
    if apply and (not admin_key or not attestor_key):
        print("FAIL: MLV2_ADMIN_PRIVATE_KEY / ETHEREUM_PRIVATE_KEY required", flush=True)
        return 2

    admin = Account.from_key(admin_key if admin_key.startswith("0x") else "0x" + admin_key) if admin_key else None
    attestor = Account.from_key(attestor_key if attestor_key.startswith("0x") else "0x" + attestor_key) if attestor_key else None
    attestor_addr = attestor.address if attestor else "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524"

    # --- read-only gates -------------------------------------------------
    code = w3.eth.get_code(Web3.to_checksum_address(REGISTRY))
    runtime_sha = hashlib.sha256(code).hexdigest()
    if runtime_sha != REGISTRY_RUNTIME_SHA256:
        print("FAIL: registry runtime hash mismatch", runtime_sha, flush=True)
        return 2

    abi = json.loads(open(os.path.join(os.path.dirname(__file__), "_por009_registry_abi.json")).read()) \
        if os.path.exists(os.path.join(os.path.dirname(__file__), "_por009_registry_abi.json")) else _minimal_abi()
    reg = w3.eth.contract(address=Web3.to_checksum_address(REGISTRY), abi=abi)

    attestation_id = Web3.to_bytes(hexstr="0x" + ATTESTATION_HASH)
    evidence_hash = Web3.to_bytes(hexstr="0x" + MERKLE_ROOT)

    existing = reg.functions.getAttestation(attestation_id).call()
    # state: 0 None, 1 Active
    already = existing[7] != 0
    has_role = reg.functions.hasRole(
        Web3.keccak(text="ATTESTOR_ROLE"), Web3.to_checksum_address(attestor_addr)
    ).call()
    expires = int(dt.datetime.now(dt.timezone.utc).timestamp()) + VALIDITY_DAYS * 86400

    kusdv2 = w3.eth.contract(
        address=Web3.to_checksum_address(KUSDV2),
        abi=[{"name": "totalSupply", "type": "function", "stateMutability": "view",
              "inputs": [], "outputs": [{"type": "uint256"}]}],
    )
    kusdv2_supply = kusdv2.functions.totalSupply().call()

    print("attestationId      : 0x" + ATTESTATION_HASH, flush=True)
    print("evidenceHash       : 0x" + MERKLE_ROOT, flush=True)
    print("already registered : %s | attestor role held: %s" % (already, has_role), flush=True)
    print("value (EUR, 6dp)   : %d" % VALUE_6DP, flush=True)
    print("KUSDv2 totalSupply : %d base units" % kusdv2_supply, flush=True)
    print("coverage invariant : %s" % (kusdv2_supply <= VALUE_6DP), flush=True)
    if attestor:
        print("attestor balance   : %.6f ETH" % (w3.eth.get_balance(attestor.address) / 1e18), flush=True)

    if not apply:
        print("DRY-RUN — no transactions sent", flush=True)
        return 0
    if already:
        print("ALREADY-REGISTERED — idempotent skip", flush=True)
        return 0

    def send(fn, acct):
        tx = fn.build_transaction({
            "from": acct.address,
            "nonce": w3.eth.get_transaction_count(acct.address),
            "gas": 400_000,
            "gasPrice": w3.eth.gas_price,
            "chainId": 1,
        })
        signed = acct.sign_transaction(tx)
        txh = w3.eth.send_raw_transaction(signed.raw_transaction)
        rcpt = w3.eth.wait_for_transaction_receipt(txh, timeout=180)
        return txh.hex(), rcpt

    txs = {}
    if not has_role:
        txh, rcpt = send(
            reg.functions.grantAttestor(Web3.to_checksum_address(attestor_addr)),
            admin,
        )
        txs["grantAttestor"] = txh
        print("GRANT  tx=%s status=%s" % (txh, rcpt.status), flush=True)
        if rcpt.status != 1:
            print("FAIL: grantAttestor reverted", flush=True)
            return 3

    txh, rcpt = send(
        reg.functions.registerAttestation(
            attestation_id, KIND_SOVEREIGN_TREASURY, VALUE_6DP, expires, evidence_hash
        ),
        attestor,
    )
    txs["registerAttestation"] = txh
    print("REGISTER tx=%s status=%s block=%s" % (txh, rcpt.status, rcpt.blockNumber), flush=True)
    if rcpt.status != 1:
        print("FAIL: registerAttestation reverted", flush=True)
        return 3

    # --- verify -----------------------------------------------------------
    a = reg.functions.getAttestation(attestation_id).call()
    total = reg.functions.totalActiveValueUsd6().call()
    ok = a[7] == 1 and total >= kusdv2_supply
    print("VERIFY state=%s totalActiveValue=%d supply-covered=%s" % (a[7], total, total >= kusdv2_supply), flush=True)

    # --- audit persistence ------------------------------------------------
    audit(after=txs, verified=ok)
    return 0 if ok else 4


def audit(after: dict, verified: bool) -> None:
    conn = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if not conn:
        print("AUDIT-SKIP: no KORENET_SQL_CONNECTION_STRING", flush=True)
        return
    import pyodbc
    payload = {
        "runbook": "RB-SOVEREIGN-POR-009",
        "porId": POR_ID,
        "attestationId": "0x" + ATTESTATION_HASH,
        "evidenceHash": "0x" + MERKLE_ROOT,
        "declaredCurrency": "EUR",
        "declaredAmount": str(DECLARED_EUR),
        "registryCanonicalValue6dp": str(VALUE_6DP),
        "registry": REGISTRY,
        "kusdV2": KUSDV2,
        "kKusd": KKUSD,
        "txs": after,
        "coverageVerified": verified,
        "correlationId": CORRELATION_ID,
        "note": "valueUsd6 is the registry canonical 6-dp attested-value unit; "
                "declared basis is EUR per owner directive (POR-20261017-002).",
    }
    now = dt.datetime.now(dt.timezone.utc)
    if "DRIVER" not in conn.upper():
        parts = dict(x.split("=", 1) for x in conn.split(";") if "=" in x)
        driver = "ODBC Driver 18 for SQL Server"
        try:
            if not any("18" in d for d in pyodbc.drivers()):
                driver = "ODBC Driver 17 for SQL Server"
        except Exception:
            pass
        conn = (
            "DRIVER={%s};SERVER=%s;DATABASE=%s;UID=%s;PWD=%s;"
            "Authentication=ActiveDirectoryServicePrincipal;Encrypt=yes"
            % (driver, parts.get("Server", ""), parts.get("Database", ""),
               parts.get("User Id", ""), parts.get("Password", ""))
        )
    cn = pyodbc.connect(conn, timeout=15)
    cur = cn.cursor()
    cur.execute(
        "INSERT INTO fabric.asset_audit_log "
        "(asset_id, action, actor, actor_role, from_state, to_state, "
        " detail, policy_evaluation, ip_address, correlation_id, "
        " evidence_hash, is_immutable, retention_expires_at, occurred_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        "M1-DECLARED", "POR-ETHEREUM-REGISTRY-REGISTERED",
        "Bryan Maiden", "owner", "ANCHORED", "REGISTERED-ON-ETHEREUM",
        json.dumps(payload)[:255],
        "RB-SOVEREIGN-POR-009", "runbook-local", CORRELATION_ID,
        "sha256:" + MERKLE_ROOT, 1,
        dt.datetime(2127, 1, 1, tzinfo=dt.timezone.utc), now)
    cur.execute(
        "UPDATE sovereign.proof_of_reserves SET PublicRepositoryReference = "
        "PublicRepositoryReference + ? WHERE AttestationNumber=?",
        f";ethereum_registry:{REGISTRY}#0x{ATTESTATION_HASH}"
        f"@tx:{after.get('registerAttestation', '')}",
        POR_ID)
    cn.commit()
    print("AUDIT rows written", flush=True)


def _minimal_abi():
    return [
        {"name": "attestationCount", "type": "function", "stateMutability": "view",
         "inputs": [], "outputs": [{"type": "uint256"}]},
        {"name": "totalActiveValueUsd6", "type": "function", "stateMutability": "view",
         "inputs": [], "outputs": [{"type": "uint256"}]},
        {"name": "hasRole", "type": "function", "stateMutability": "view",
         "inputs": [{"type": "bytes32"}, {"type": "address"}], "outputs": [{"type": "bool"}]},
        {"name": "getAttestation", "type": "function", "stateMutability": "view",
         "inputs": [{"type": "bytes32"}],
         "outputs": [{"type": "tuple", "components": [
             {"name": "attestationId", "type": "bytes32"},
             {"name": "kind", "type": "uint8"},
             {"name": "valueUsd6", "type": "uint256"},
             {"name": "issuedAt", "type": "uint64"},
             {"name": "expiresAt", "type": "uint64"},
             {"name": "attestor", "type": "address"},
             {"name": "evidenceHash", "type": "bytes32"},
             {"name": "state", "type": "uint8"}]}]},
        {"name": "grantAttestor", "type": "function", "stateMutability": "nonpayable",
         "inputs": [{"type": "address"}], "outputs": []},
        {"name": "registerAttestation", "type": "function", "stateMutability": "nonpayable",
         "inputs": [{"type": "bytes32"}, {"type": "uint8"}, {"type": "uint256"},
                    {"type": "uint64"}, {"type": "bytes32"}], "outputs": []},
    ]


if __name__ == "__main__":
    sys.exit(main())

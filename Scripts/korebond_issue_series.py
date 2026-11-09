#!/usr/bin/env python3
"""KoreBond issuance driver — RB-KORECHAIN-KOREBOND-SERIES support tooling.

Two modes:

  deploy   Deploy a fresh KoreBond(admin=KV_ISSUER, uri) on chain 7777 using
           the raw deployer key from the korechain-genesis-deploy secret.
           Needed because the stage-10 KoreBond admin (0x703f…, the
           korechain-genesis-superadmin HSM key) was created under the legacy
           'SECP256K1' curve name, which Azure Key Vault cannot sign ES256K
           with — the key is correct but unsignable. The new admin is the
           'korechain-korebond-issuer' P-256K HSM key (in-vault, non-exportable,
           signable).

  issue    Call issueSeries() for every bond row in the source JSON. Each tx
           is signed by the HSM issuer key via the Key Vault REST sign
           endpoint — the private key never leaves the vault. v is recovered
           locally against the derived issuer address.

Dry-run by default; --execute broadcasts transactions. Emits a hash-addressed
evidence document under --evidence-dir.
"""
import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import rlp
from eth_keys import keys as eth_keys
from eth_utils import keccak
from web3 import Web3

RPC_URL = "https://rpc.korenet.cloud"
CHAIN_ID = 7777
KV_VAULT = "korenet-genesis-hsm"
KV_ISSUER_KEY = "korechain-korebond-issuer"
KV_ISSUER_VERSION = "a0606454404d490b802d21638bc1e174"
ISSUER_ADDRESS = "0x97eae5eab9c8c364672a239f5ca5d45616c4d943"
KOREBOND_URI = "https://korenet.cloud/metadata/korebond/{id}.json"
M1_SETTLEMENT_TOKEN = "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9"  # KUSDv2, 6dp

ARTIFACT = Path("KoreNet.Blockchain/artifacts_estate/KoreBond.json")


def rpc(method, params):
    req = urllib.request.Request(
        RPC_URL,
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json"},
    )
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def kv_access_token() -> str:
    env = os.environ.get("AZ_KV_TOKEN")
    if env:
        return env.strip()
    out = subprocess.run(
        ["az.cmd", "account", "get-access-token", "--resource", "https://vault.azure.net",
         "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True, check=True, shell=True,
    )
    return out.stdout.strip()


def kv_sign(token: str, digest: bytes) -> tuple[int, int]:
    """Sign a 32-byte digest with the issuer key in-vault. Returns (r, s)."""
    value = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    kid = f"https://{KV_VAULT}.vault.azure.net/keys/{KV_ISSUER_KEY}/{KV_ISSUER_VERSION}"
    req = urllib.request.Request(
        f"{kid}/sign?api-version=7.4",
        data=json.dumps({"alg": "ES256K", "value": value}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    out = json.load(urllib.request.urlopen(req, timeout=60))
    sig = base64.urlsafe_b64decode(out["value"] + "=" * (-len(out["value"]) % 4))
    return int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")


def _recover_v(digest: bytes, r: int, s: int, expected: str) -> tuple[int, int]:
    """Low-s normalise and find recid whose recovered address == expected."""
    n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    if s > n // 2:
        s = n - s
    for recid in (0, 1):
        cand = eth_keys.Signature(vrs=(recid, r, s))
        if cand.recover_public_key_from_msg_hash(digest).to_checksum_address() == Web3.to_checksum_address(expected):
            return CHAIN_ID * 2 + 35 + recid, s
    raise RuntimeError("could not recover issuer address from HSM signature")


def kv_send(token: str, tx_fields: dict) -> str:
    """EIP-155 legacy tx signed in-vault; returns tx hash."""
    sender = ISSUER_ADDRESS
    nonce = rpc("eth_getTransactionCount", [sender, "pending"])
    if isinstance(nonce, str):
        nonce = int(nonce, 16)
    gas = int(rpc("eth_estimateGas", [tx_fields | {"from": sender}]), 16) * 12 // 10
    unsigned = [nonce, 0, gas, bytes.fromhex(tx_fields["to"][2:]), 0,
                bytes.fromhex(tx_fields["data"][2:]), CHAIN_ID, 0, 0]
    digest = keccak(rlp.encode(unsigned))
    r, s = kv_sign(token, digest)
    v, s = _recover_v(digest, r, s, sender)
    raw = "0x" + rlp.encode([nonce, 0, gas, bytes.fromhex(tx_fields["to"][2:]), 0,
                           bytes.fromhex(tx_fields["data"][2:]), v, r, s]).hex()
    return rpc("eth_sendRawTransaction", [raw])


def wait_receipt(txh: str, tries: int = 30) -> dict:
    for _ in range(tries):
        r = rpc("eth_getTransactionReceipt", [txh])
        if r and r.get("blockNumber"):
            return r
        time.sleep(4)
    raise RuntimeError(f"no receipt for {txh}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["deploy", "issue"])
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--bond-address", help="KoreBond address (issue mode)")
    ap.add_argument("--source", default="artifacts/runbooks/stage10-korebond-series-source.json")
    ap.add_argument("--evidence-dir", default="deployments/sovereign_evidence/stage10")
    ap.add_argument("--correlation-id", default="STAGE10-KOREBOND-SERIES-20260929")
    args = ap.parse_args()

    artifact = json.loads(ARTIFACT.read_text())

    if args.mode == "deploy":
        from eth_abi import encode as abi_encode
        from eth_keys import keys as _k

        deployer = os.environ["KORECHAIN_DEPLOYER_KEY"].strip().removeprefix("0x")
        pk = _k.PrivateKey(bytes.fromhex(deployer))
        sender = pk.public_key.to_checksum_address()
        calldata = artifact["bytecode"].removeprefix("0x") + abi_encode(
            ["address", "string"], [ISSUER_ADDRESS, KOREBOND_URI]).hex()
        nonce = rpc("eth_getTransactionCount", [sender, "pending"])
        nonce_i = int(nonce, 16) if isinstance(nonce, str) else nonce
        gas = int(rpc("eth_estimateGas", [
            {"from": sender, "data": "0x" + calldata}]), 16) * 12 // 10
        unsigned = [nonce_i, 0, gas, b"", 0, bytes.fromhex(calldata),
                    CHAIN_ID, 0, 0]
        sig = pk.sign_msg_hash(keccak(rlp.encode(unsigned)))
        v = CHAIN_ID * 2 + 35 + sig.v
        raw = rlp.encode([nonce_i, 0, gas, b"", 0, bytes.fromhex(calldata),
                          v, sig.r, sig.s])
        if args.execute:
            txh = rpc("eth_sendRawTransaction", ["0x" + raw.hex()])
            rcpt = wait_receipt(txh)
            if rcpt["status"] != "0x1":
                raise SystemExit(f"deploy reverted: {txh}")
            print(json.dumps({"mode": "deploy", "tx": txh,
                              "koreBond": rcpt["contractAddress"],
                              "block": int(rcpt["blockNumber"], 16)}))
        else:
            print(json.dumps({"mode": "deploy", "dry_run": True,
                              "deployer": sender, "gas": gas}))
        return

    # ---- issue mode ----
    if not args.bond_address:
        raise SystemExit("--bond-address required for issue mode")
    bond = args.bond_address
    rows = json.load(open(args.source))
    from eth_abi import encode as abi_encode
    sel = keccak(
        text="issueSeries(string,string,address,address,uint256,uint256,uint256,uint32,uint64)"
    )[:4].hex()

    # Sanity: issuer holds ISSUER_ROLE on target contract.
    issuer_role = "0x" + keccak(text="ISSUER_ROLE").hex()
    ok = rpc("eth_call", [{"to": bond, "data": "0x91d14854" + issuer_role[2:].rjust(64, "0")
                           + ISSUER_ADDRESS[2:].lower().rjust(64, "0")}, "latest"])
    if not ok or not ok.endswith("1"):
        raise SystemExit(f"{ISSUER_ADDRESS} lacks ISSUER_ROLE on {bond}")

    maturity = int(datetime(2099, 12, 31, tzinfo=timezone.utc).timestamp())
    now = int(time.time())
    tenor = maturity - now

    plan = []
    for r in rows:
        face = int(float(r["face_value"]))
        plan.append({
            "bond_id": r["bond_id"],
            "isin": r["isin"],
            "issuer": r["issuer"],
            "currency_token": M1_SETTLEMENT_TOKEN,
            "denominated_ccy": r["currency"],
            "receiver": ISSUER_ADDRESS,
            "units": face,
            "principal": 1_000_000,  # 1 KUSDv2 per unit => unit = 1 face unit
            "couponBps": int(round(float(r["coupon_rate_pct"] or 0) * 100)),
            "couponIntervals": 1,
            "tenorSeconds": tenor,
        })

    report = {"runbookRef": "RB-KORECHAIN-MONETARY-REDEPLOY-001:ESTATE_PHASES_1_TO_7",
              "correlationId": args.correlation_id,
              "capturedAt": datetime.now(timezone.utc).isoformat(),
              "koreBond": bond, "issuer": ISSUER_ADDRESS,
              "issuerKey": f"{KV_VAULT}/{KV_ISSUER_KEY} (P-256K HSM, in-vault sign)",
              "series": [], "mode": "EXECUTED" if args.execute else "DRY_RUN"}

    if not args.execute:
        report["series"] = [{"bond_id": p["bond_id"], "isin": p["isin"], "units": p["units"],
                             "face_ccy": p["denominated_ccy"]} for p in plan]
        out = report
    else:
        token = kv_access_token()
        for p in plan:
            data = "0x" + sel + abi_encode(
                ["string", "string", "address", "address", "uint256",
                 "uint256", "uint256", "uint32", "uint64"],
                [p["isin"], p["issuer"], p["currency_token"], p["receiver"],
                 p["units"], p["principal"], p["couponBps"], p["couponIntervals"],
                 p["tenorSeconds"]],
            ).hex()
            txh = kv_send(token, {"to": bond, "data": data})
            rcpt = wait_receipt(txh)
            if rcpt["status"] != "0x1":
                raise SystemExit(f"issueSeries reverted for {p['bond_id']}: {txh}")
            # SeriesIssued(uint256 indexed id,...) — topic1 is the series id.
            sid = int(rcpt["logs"][0]["topics"][1], 16) if rcpt["logs"] else None
            entry = dict(p)
            entry.update({"tx": txh, "seriesId": sid,
                          "block": int(rcpt["blockNumber"], 16)})
            report["series"].append(entry)
            print(f"issued {p['bond_id']} -> series {sid} tx {txh}", flush=True)
        out = report

    digest = hashlib.sha256(
        json.dumps(out, sort_keys=True, default=str).encode()).hexdigest()
    if args.execute:
        target = Path(args.evidence_dir)
        target.mkdir(parents=True, exist_ok=True)
        f = target / f"korebond-series-issuance-{digest[:16]}.json"
        f.write_text(json.dumps(out, indent=2, default=str))
        out["evidenceFile"] = str(f)
    out["reportSha256"] = digest
    print(json.dumps({"mode": report["mode"], "series": len(report["series"]),
                      "reportSha256": digest}))


if __name__ == "__main__":
    main()

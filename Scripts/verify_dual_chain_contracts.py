#!/usr/bin/env python3
"""Dual-chain contract presence verifier.

Verifies every contract in the estate deploy evidence actually has bytecode
on-chain, and that runtime SHA-256 matches the recorded hash:

    Ethereum mainnet  : evidence/ethereum-estate/deploy-evidence.json      (chain 1)
    KoreChain canon   : evidence/korechain-estate/deploy-evidence-*.json   (chain 7777)

Also verifies the monetary foundation contracts that pre-date the estate runs
(M1/KSOVv2/Timelock/MonetaryLayerV2 on KoreChain; M1/KSOVv2 on Ethereum).

Writes evidence/dual-chain-contract-verify-<date>.json. Fail-closed: exits 2
on wrong chainId or unreachable RPC; exits 1 if any contract is missing or
its bytecode hash diverges from evidence.
"""

from __future__ import annotations

import glob
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from web3 import Web3

REPO = Path(__file__).resolve().parent.parent

CHAINS = {
    "ethereum": {
        "rpc": "https://ethereum-rpc.publicnode.com",
        "chainId": 1,
        "evidence": REPO / "evidence" / "ethereum-estate" / "deploy-evidence.json",
        # Monetary foundation deployed outside the estate run.
        "extra": {
            "M1KUSDv2": "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
            "VaultReserveOracle": "0x6E4B8B1a11f8e07102e52b85850ca85A97F8534f",
            "KoreCosignatoryMultisig": "0xaF3e508335c7853BA433fA2543fA22db8cFbcec5",
            "MasterWallet_KORE-M1E": "0x7c32038230BD38Bcc075498b21542D30CeE9775D",
        },
    },
    "korechain": {
        "rpc": "https://rpc.korenet.cloud",
        "chainId": 7777,
        "evidence": None,  # resolved to newest evidence/korechain-estate/deploy-evidence-*.json
        "extra": {
            "M1KUSDv2": "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9",
            "KSOVv2": "0x3f32d6a4142aeb910e7c2b915080d0ca5a3b4fa6",
            "MonetaryLayerV2": "0x779fe5f22f273c106ca46bd5410ba1096385d35f",
            "KoreTimelock": "0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad",
            "VaultReserveOracle": "0xD068a557776D1fD60E4b0aA15dE84776108515C3",
            "KoreCosignatoryMultisig": "0xD2Fb2545333DD76e08Efe1707c7E8bf99803Ff78",
            "MasterWallet_KORE-TF1": "0x3D6b997071d49cC623E31631812ba1a01372F161",
            "MasterWallet_KORE-M1E": "0x8552CE8421C2A8772624f08Aea737304602C473b",
        },
    },
}


def rpc(w3: Web3, method: str, params: list):
    return w3.provider.make_request(method, params)["result"]


def main() -> int:
    report = {"generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "chains": {}}
    overall_bad = False

    for slug, cfg in CHAINS.items():
        w3 = Web3(Web3.HTTPProvider(cfg["rpc"], request_kwargs={"timeout": 30}))
        try:
            cid = w3.eth.chain_id
            head = w3.eth.block_number
        except Exception as e:
            print(f"FAIL-CLOSED {slug}: RPC unreachable: {e}", file=sys.stderr)
            return 2
        if cid != cfg["chainId"]:
            print(f"FAIL-CLOSED {slug}: expected chainId {cfg['chainId']}, got {cid}",
                  file=sys.stderr)
            return 2

        ev_path = cfg["evidence"]
        if ev_path is None:
            cands = sorted(glob.glob(str(REPO / "evidence" / "korechain-estate"
                                         / "deploy-evidence-*.json")))
            if not cands:
                print(f"FAIL-CLOSED {slug}: no korechain-estate deploy evidence found",
                      file=sys.stderr)
                return 2
            ev_path = Path(cands[-1])
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
        contracts = ev["deployedContracts"]
        if isinstance(contracts, str):
            contracts = json.loads(contracts)

        chain_rep = {"rpc": cfg["rpc"], "chainId": cid, "headBlock": head,
                     "evidence": str(ev_path.relative_to(REPO)), "contracts": {},
                     "extra": {}}
        ok = mism = miss = 0
        for name, info in sorted(contracts.items()):
            addr = info["address"]
            exp = info.get("runtimeCodeSha256")
            try:
                code = rpc(w3, "eth_getCode", [Web3.to_checksum_address(addr), "latest"])
            except Exception as e:
                chain_rep["contracts"][name] = {"address": addr, "status": "RPC_ERR",
                                                "error": str(e)[:120]}
                miss += 1
                continue
            code_bytes = bytes.fromhex(code[2:]) if code.startswith("0x") else b""
            if not code_bytes:
                chain_rep["contracts"][name] = {"address": addr, "status": "NO_CODE"}
                miss += 1
                continue
            h = hashlib.sha256(code_bytes).hexdigest()
            if exp and h != exp:
                chain_rep["contracts"][name] = {"address": addr, "status": "SHA_MISMATCH",
                                                "evidenceSha": exp, "liveSha": h,
                                                "codeBytes": len(code_bytes)}
                mism += 1
            else:
                chain_rep["contracts"][name] = {"address": addr, "status": "VERIFIED",
                                                "runtimeSha": h, "codeBytes": len(code_bytes)}
                ok += 1

        for name, addr in cfg["extra"].items():
            try:
                code = rpc(w3, "eth_getCode", [Web3.to_checksum_address(addr), "latest"])
                present = len(code) > 2
            except Exception as e:
                chain_rep["extra"][name] = {"address": addr, "status": "RPC_ERR",
                                            "error": str(e)[:120]}
                miss += 1
                continue
            chain_rep["extra"][name] = {"address": addr,
                                        "status": "PRESENT" if present else "NO_CODE"}
            if not present:
                miss += 1

        chain_rep["summary"] = {"verified": ok, "shaMismatch": mism, "missing": miss,
                                "total": len(contracts) + len(cfg["extra"])}
        report["chains"][slug] = chain_rep
        if mism or miss:
            overall_bad = True
        print(f"{slug}: verified={ok} sha_mismatch={mism} missing={miss} "
              f"head={head}")

    out = REPO / "evidence" / f"dual-chain-contract-verify-{datetime.now(timezone.utc):%Y%m%d}.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(REPO)} sha256:{hashlib.sha256(out.read_bytes()).hexdigest()[:16]}")
    return 1 if overall_bad else 0


if __name__ == "__main__":
    sys.exit(main())

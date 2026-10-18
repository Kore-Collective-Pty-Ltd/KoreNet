#!/usr/bin/env python3
"""RB-SOVEREIGN-MINT-MLAYER-001 — mint via MonetaryLayerV2 (backed mints only).

Deployed-variant truth (probed live on ethereum-mainnet, runtime sha256
6480c36c…  matching deployments/m1-mainnet-1791260712820.json): the live
MonetaryLayerV2 is the estate variant in contracts_v2/MonetaryLayerV2.sol —
roles are POLICY_ADMIN_ROLE / OPERATOR_ROLE (there is no TREASURY_ROLE or
mintM2 on-chain), genesis must be seeded once via seedGenesis(m0Usd6) before
mintM1 works, and mintM1 draws against m0SovereignReserves x reserveRatioBps
(reverts past the headroom). KSOVv2 has no MLV2 mint path in this build; it is
minted by a CONTROLLER_ROLE holder calling KSOVv2.mint() directly — still
on-chain role-gated, and the recipient must hold SOVEREIGN_HOLDER_ROLE.

Gate (canonical KoreNet runbook contract — financial state change):

  * KORENET_RUNBOOK_ID must equal the runbook id
  * KORENET_CONFIRMATION_PHRASE must equal
        CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-MINT-MLAYER-001
  * parameters.executionIntentObject = {"runbookId": ...,
        "requestedAction": "MINT_VIA_MONETARY_LAYER"}
  * parameters.approvalRef — PNR / signed approval envelope reference —
        REQUIRED for any broadcast
  * parameters.execute = true commits; anything else simulates only.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):

  mintBatchId     REQUIRED unique id — idempotency key; an existing evidence
                  envelope for the batch reports ALREADY_SATISFIED
  mints           list of {"asset": "KUSDV2"|"KSOVV2", "amountUsd6": <int>,
                  "to": <address>} — 6-decimal units (500,000 -> 500000000000)
  to              default recipient (default: treasurySafe 0xa513…C853)
  genesisM0Usd6   seed M0 reserve when genesisSeedComplete==false.
                  Default: sum of requested KUSDV2 amounts (exact 1:1 cover).
  grantRoles      "auto" — admin grants any missing OPERATOR_ROLE (MLV2),
                  CONTROLLER_ROLE and SOVEREIGN_HOLDER_ROLE (token) needed by
                  the plan. Default: fail closed on any missing role.
  reason          mint reason string (default embeds mintBatchId+correlationId)
  execute         true to broadcast

Env:

  ETH_RPC_URL               JSON-RPC (default localhost:18545)
  MLV2_ADMIN_PRIVATE_KEY    MonetaryLayerV2 admin (Key Vault ref only)
  ETHEREUM_PRIVATE_KEY      mint signer; if absent the admin key signs
                            (admin self-grants the needed roles)
  KORENET_SQL_CONNECTION_STRING  audit persistence (optional)
  KORENET_EVIDENCE_DIR      envelope output dir (default ./evidence/exchange-genesis)

Post-verify per mint: receipt.status == 1, balanceOf(to) increased by exactly
the mint amount, sealed envelope written for RB-KOREEXCHANGE-ASSET-REGISTER-001.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-SOVEREIGN-MINT-MLAYER-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "MINT_VIA_MONETARY_LAYER"

MLV2 = "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3"
RESERVES = "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA"
TREASURY_SAFE = "0xa513E6E4b8f2a923D98304ec87F64353C4D5C853"
TOKENS = {
    "KUSDV2": {
        "address": "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
        "mint_fn": "mintM1",
    },
    "KSOVV2": {
        "address": "0x5b61f82e9d8495dd33957D449746780348e3F50b",
        "mint_fn": "mintM2",
    },
}
EXPECTED_CHAIN_ID = 1
REPO = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = Path(
    os.environ.get("KORENET_EVIDENCE_DIR")
    or REPO / "evidence" / "exchange-genesis"
)


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "sovereign.mint.mlayer",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": True,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(correlation_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        fail(correlation_id, "runbook parameters must be an object")
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    mints = parameters.get("mints")
    if not isinstance(mints, list) or not mints:
        fail(correlation_id, "parameters.mints must be a non-empty list")
    for m in mints:
        if not isinstance(m, dict) or m.get("asset") not in TOKENS:
            fail(correlation_id, "unknown asset in mints", asset=m)
        try:
            if int(m.get("amountUsd6", 0)) <= 0:
                raise ValueError
        except (TypeError, ValueError):
            fail(correlation_id, "amountUsd6 must be a positive integer",
                 mint=m)
        to = m.get("to") or parameters.get("to") or TREASURY_SAFE
        if not (isinstance(to, str) and to.startswith("0x") and len(to) == 42):
            fail(correlation_id, "invalid recipient address", mint=m)
    if parameters.get("execute") is True:
        approval = parameters.get("approvalRef")
        if not isinstance(approval, str) or not approval.strip():
            fail(
                correlation_id,
                "approvalRef (PNR / signed approval envelope) is required "
                "for any mint broadcast",
            )
        if not parameters.get("mintBatchId"):
            fail(correlation_id, "mintBatchId is required when executing")
    return parameters.get("execute") is True


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    actor = os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")
    approval_ref = (parameters.get("approvalRef") or "").strip() or None
    batch_id = parameters.get("mintBatchId") or f"DRY-{correlation_id[:8]}"
    reason_base = parameters.get("reason") or (
        f"{RUNBOOK_ID}:{batch_id}:{correlation_id}"
    )

    try:
        from web3 import Web3
        from eth_account import Account
    except ImportError as exc:
        fail(correlation_id, "web3/eth_account required", error=str(exc))

    w3 = Web3(Web3.HTTPProvider(
        os.environ.get("ETH_RPC_URL", "http://localhost:18545"),
        request_kwargs={"timeout": 30},
    ))
    if not w3.is_connected():
        fail(correlation_id, "ethereum RPC unreachable")
    if w3.eth.chain_id != EXPECTED_CHAIN_ID:
        fail(correlation_id, "not ethereum mainnet", chainId=w3.eth.chain_id)

    try:
        from Crypto.Hash import keccak
    except ImportError as exc:
        fail(correlation_id, "pycryptodome (Crypto.Hash.keccak) required",
             error=str(exc))

    def sel(sig: str) -> bytes:
        h = keccak.new(digest_bits=256)
        h.update(sig.encode())
        return bytes.fromhex(h.hexdigest())[:4]

    def call(to: str, data: bytes, from_addr: str | None = None):
        tx = {"to": Web3.to_checksum_address(to), "data": "0x" + data.hex()}
        if from_addr:
            tx["from"] = Web3.to_checksum_address(from_addr)
        return w3.eth.call(tx)

    # ------------------------------------------------------------------
    # Idempotency: an existing envelope for this batch means it already ran.
    # ------------------------------------------------------------------
    envelope_glob = list(EVIDENCE_DIR.glob(f"mint-{batch_id}-*.json"))
    if should_execute and envelope_glob:
        emit(
            "ALREADY_SATISFIED",
            correlation_id,
            f"mint batch {batch_id} already executed — evidence exists; "
            "no re-broadcast",
            existing=[p.name for p in envelope_glob],
        )
        return

    # ------------------------------------------------------------------
    # Read-only preflight — every check must pass before any signature.
    # ------------------------------------------------------------------
    block = w3.eth.block_number
    preflight: list[dict] = []
    ok = True

    def check(name: str, passed: bool, detail: Any = None) -> None:
        nonlocal ok
        ok = ok and passed
        preflight.append({"check": name, "pass": passed, "detail": detail})

    code = w3.eth.get_code(Web3.to_checksum_address(MLV2))
    check("mlv2_deployed", len(code) > 0, f"{len(code)}B")
    code_r = w3.eth.get_code(Web3.to_checksum_address(RESERVES))
    check("reserve_registry_deployed", len(code_r) > 0, f"{len(code_r)}B")

    total_reserves = int.from_bytes(
        call(RESERVES, sel("totalActiveValueUsd6()")), "big"
    )
    check("reserve_registry_readable", total_reserves >= 0,
          {"totalActiveValueUsd6": total_reserves})

    treasury_key = os.environ.get("ETHEREUM_PRIVATE_KEY", "").strip()
    admin_key = os.environ.get("MLV2_ADMIN_PRIVATE_KEY", "").strip()
    treasury = Account.from_key(
        treasury_key if treasury_key.startswith("0x") else "0x" + treasury_key
    ) if treasury_key else None
    admin = Account.from_key(
        admin_key if admin_key.startswith("0x") else "0x" + admin_key
    ) if admin_key else None
    if treasury is None and admin is not None:
        # Admin-as-signer: DEFAULT_ADMIN may hold the mint key and self-grant
        # TREASURY_ROLE. Identity of keys is an operational fact, not assumed.
        treasury = admin
    if should_execute and treasury is None:
        fail(correlation_id,
             "ETHEREUM_PRIVATE_KEY or MLV2_ADMIN_PRIVATE_KEY required "
             "to sign mints")
    if should_execute and parameters.get("grantTreasuryRole") == "auto" \
            and admin is None:
        fail(correlation_id,
             "MLV2_ADMIN_PRIVATE_KEY required for grantTreasuryRole=auto")

    treasury_addr = treasury.address if treasury else None
    admin_addr = admin.address if admin else None

    def has_role(contract: str, role: bytes, acct: str) -> bool:
        data = sel("hasRole(bytes32,address)") + role + \
            bytes.fromhex(acct.lower().replace("0x", "").rjust(64, "0"))
        try:
            return int.from_bytes(call(contract, data), "big") == 1
        except Exception:
            return False

    mlv2 = Web3.to_checksum_address(MLV2)
    ZERO_ROLE = bytes(32)

    def _view_u256(addr: str, fn: str) -> int | None:
        try:
            return int.from_bytes(call(addr, sel(fn)), "big")
        except Exception:
            return None

    # Deployed-variant reads (all verified callable on the live build).
    genesis_seeded = bool(_view_u256(MLV2, "genesisSeedComplete()"))
    reserve_ratio = _view_u256(MLV2, "reserveRatioBps()")
    m0_reserves = _view_u256(MLV2, "m0SovereignReserves()")
    headroom = _view_u256(MLV2, "m1MintableHeadroom()")
    m1_minted = _view_u256(MLV2, "m1TotalMinted()")
    paused = _view_u256(MLV2, "paused()")
    m1_token = _view_u256(MLV2, "m1Token()")
    check("mlv2_not_paused", paused == 0, paused)
    check("mlv2_m1token_is_kusdv2",
          m1_token == int(TOKENS["KUSDV2"]["address"], 16),
          m1_token and hex(m1_token))
    check("genesis_state", True,
          {"seeded": genesis_seeded, "m0SovereignReserves": m0_reserves,
           "reserveRatioBps": reserve_ratio, "m1MintableHeadroom": headroom,
           "m1TotalMinted": m1_minted})

    OPERATOR_ROLE = _role("OPERATOR_ROLE")
    CONTROLLER_ROLE = _role("CONTROLLER_ROLE")
    SOVEREIGN_HOLDER_ROLE = _role("SOVEREIGN_HOLDER_ROLE")

    results: list[dict] = []
    steps: list[dict] = []  # ordered {signer, contract, data, label}
    grants_requested = parameters.get("grantRoles") == "auto"
    admin_needed = False

    # --- KUSDV2 leg -----------------------------------------------------
    kusd_plan = [m for m in parameters["mints"] if m["asset"] == "KUSDV2"]
    kusd_total = sum(int(m["amountUsd6"]) for m in kusd_plan)
    if kusd_plan:
        if not genesis_seeded:
            m0 = int(parameters.get("genesisM0Usd6") or kusd_total)
            check("genesis_seed_amount", m0 >= kusd_total,
                  {"m0Usd6": m0, "requiredUsd6": kusd_total})
            steps.append({"signer": "admin", "contract": MLV2,
                          "data": sel("seedGenesis(uint256)")
                                  + m0.to_bytes(32, "big"),
                          "label": f"seedGenesis({m0})"})
            effective_headroom = m0  # ratio applied below
        else:
            effective_headroom = headroom or 0
        # headroom the contract will allow: reserves * ratio / 10000
        effective_headroom = (effective_headroom * (reserve_ratio or 0)
                              // 10_000)
        check("m1_headroom_covers_plan", kusd_total <= effective_headroom,
              {"planUsd6": kusd_total, "effectiveHeadroom": effective_headroom})
        if treasury_addr:
            has_op = has_role(MLV2, OPERATOR_ROLE, treasury_addr)
            check("signer_operator_role", has_op or grants_requested,
                  {"signer": treasury_addr, "operator": has_op})
            if not has_op:
                admin_needed = True
                steps.append({"signer": "admin", "contract": MLV2,
                              "data": _encode_grant(sel, OPERATOR_ROLE,
                                                    treasury_addr),
                              "label": "MLV2.grantRole(OPERATOR_ROLE)"})
        for m in kusd_plan:
            to = m.get("to") or parameters.get("to") or TREASURY_SAFE
            amount = int(m["amountUsd6"])
            reason = f"{reason_base}:KUSDV2"
            before = _balance_of(w3, sel, TOKENS["KUSDV2"]["address"], to)
            results.append({"asset": "KUSDV2", "to": to, "amountUsd6": amount,
                            "token": TOKENS["KUSDV2"]["address"],
                            "via": "MLV2.mintM1", "balanceBefore": before})
            steps.append({"signer": "treasury", "contract": MLV2,
                          "data": _encode_mint(sel, "mintM1", to, amount,
                                               reason),
                          "label": f"mintM1({to[:10]},{amount})"})

    # --- KSOVV2 leg — direct CONTROLLER-gated token mint ----------------
    ksov_plan = [m for m in parameters["mints"] if m["asset"] == "KSOVV2"]
    if ksov_plan:
        ksov = TOKENS["KSOVV2"]["address"]
        check("ksovv2_deployed",
              len(w3.eth.get_code(Web3.to_checksum_address(ksov))) > 0, None)
        check("ksovv2_not_paused",
              _view_u256(ksov, "paused()") == 0, None)
        if treasury_addr:
            has_ctl = has_role(ksov, CONTROLLER_ROLE, treasury_addr)
            check("signer_controller_role", has_ctl or grants_requested,
                  {"signer": treasury_addr, "controller": has_ctl})
            if not has_ctl:
                admin_needed = True
                steps.append({"signer": "admin", "contract": ksov,
                              "data": _encode_grant(sel, CONTROLLER_ROLE,
                                                    treasury_addr),
                              "label": "KSOVV2.grantRole(CONTROLLER_ROLE)"})
        for m in ksov_plan:
            to = m.get("to") or parameters.get("to") or TREASURY_SAFE
            amount = int(m["amountUsd6"])
            has_holder = has_role(ksov, SOVEREIGN_HOLDER_ROLE, to)
            check("recipient_sovereign_holder", has_holder or grants_requested,
                  {"to": to, "sovereignHolder": has_holder})
            if not has_holder:
                admin_needed = True
                steps.append({"signer": "admin", "contract": ksov,
                              "data": _encode_grant(sel,
                                                    SOVEREIGN_HOLDER_ROLE, to),
                              "label": "KSOVV2.grantRole(SOVEREIGN_HOLDER)"})
            before = _balance_of(w3, sel, ksov, to)
            results.append({"asset": "KSOVV2", "to": to, "amountUsd6": amount,
                            "token": ksov, "via": "KSOVV2.mint (controller)",
                            "balanceBefore": before})
            steps.append({"signer": "treasury", "contract": ksov,
                          "data": _encode_mint(sel, "mint", to, amount,
                                               f"{reason_base}:KSOVV2"),
                          "label": f"KSOVV2.mint({to[:10]},{amount})"})

    if admin_needed and admin is None and should_execute:
        fail(correlation_id,
             "MLV2_ADMIN_PRIVATE_KEY required — plan needs admin role grants "
             "or genesis seed", stepsPlanned=[s["label"] for s in steps])
    if admin_needed:
        check("admin_has_default_admin",
              has_role(MLV2, ZERO_ROLE, admin_addr or "0x" + "0" * 40),
              {"admin": admin_addr})

    # Gas budget per signer — label-shaped worst-case estimates; every tx is
    # still gas-estimated for real at send time (estimateGas reverts fail
    # closed before broadcast).
    _GAS_WORST = {"grantRole": 80_000, "seedGenesis": 120_000, "mint": 250_000}

    def _step_gas(label: str) -> int:
        for k, v in _GAS_WORST.items():
            if k in label:
                return v
        return 350_000

    gas_price = w3.eth.gas_price
    per_signer_gas: dict[str, int] = {}
    for s in steps:
        key = s["signer"]
        per_signer_gas[key] = per_signer_gas.get(key, 0) + _step_gas(s["label"])
    for who, gas_units in per_signer_gas.items():
        acct = {"admin": admin, "treasury": treasury}[who]
        if not acct:
            continue
        bal = w3.eth.get_balance(Web3.to_checksum_address(acct.address))
        check(f"{who}_gas_balance", bal >= gas_units * gas_price,
              {"address": acct.address, "balanceWei": bal,
               "budgetWei": gas_units * gas_price,
               "gasPriceGwei": gas_price / 1e9})

    if not should_execute:
        emit(
            "DRY_RUN",
            correlation_id,
            "mint plan simulated — nothing broadcast",
            blockNumber=block,
            mints=results,
            plannedSteps=[s["label"] for s in steps],
            preflight=preflight,
            requiredConfirmationPhrase=EXPECTED_PHRASE,
        )
        return

    if not ok:
        fail(correlation_id, "preflight failed — refusing to broadcast",
             preflight=preflight, mints=results,
             plannedSteps=[s["label"] for s in steps])

    # ------------------------------------------------------------------
    # Execute: ordered steps — grants/seed first, then each mint.
    # ------------------------------------------------------------------
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    txs: list[dict] = []
    signers = {"admin": admin, "treasury": treasury}

    def _send(who: str, to_addr: str, data: bytes, label: str):
        signer = signers[who]
        tx = {
            "to": Web3.to_checksum_address(to_addr),
            "data": data,
            "nonce": w3.eth.get_transaction_count(signer.address, "pending"),
            "chainId": EXPECTED_CHAIN_ID,
            "gas": 0,
        }
        est = w3.eth.estimate_gas({**tx, "from": signer.address})
        tx["gas"] = int(est * 1.2)
        tx["gasPrice"] = w3.eth.gas_price
        bal = w3.eth.get_balance(signer.address)
        if bal < tx["gas"] * tx["gasPrice"]:
            fail(correlation_id, f"{label}: signer out of gas — earlier steps "
                                 "already mined; reconcile before retry",
                 signer=signer.address, needWei=tx["gas"] * tx["gasPrice"],
                 balanceWei=bal, txs=txs)
        signed = signer.sign_transaction(tx)
        h = w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = w3.eth.wait_for_transaction_receipt(h, timeout=600)
        txs.append({
            "label": label, "txHash": h.hex(), "from": signer.address,
            "status": receipt.status, "block": receipt.blockNumber,
            "gasUsed": receipt.gasUsed,
        })
        if receipt.status != 1:
            fail(correlation_id, f"{label} reverted on-chain — earlier steps "
                                 "are already mined; reconcile before retry",
                 txHash=h.hex(), txs=txs)

    for step in steps:
        _send(step["signer"], step["contract"], step["data"], step["label"])

    mint_txs = [t for t in txs if "mint" in t["label"].lower()]
    for plan, txr in zip(results, mint_txs):
        after = _balance_of(w3, sel, plan["token"], plan["to"])
        expected = plan["balanceBefore"] + _token_units(
            w3, sel, plan["token"], int(plan["amountUsd6"]))
        if after != expected:
            fail(correlation_id,
                 "post-mint balance mismatch — reconcile before retry",
                 asset=plan["asset"], expected=expected, actual=after)
        env = {
            "status": "ATTESTED",
            "kind": "onchain_mint_observation",
            "assetCode": plan["asset"],
            "network": "ethereum-mainnet",
            "chainId": EXPECTED_CHAIN_ID,
            "contractAddress": plan["token"],
            "contractDeployed": True,
            "walletAddress": plan["to"],
            "confirmedBalance": after,
            "blockNumber": w3.eth.block_number,
            "mintBatchId": batch_id,
            "mintTx": txr["txHash"],
            "via": plan["via"],
            "approvalRef": approval_ref,
            "correlationId": correlation_id,
            "observedAt": datetime.now(timezone.utc).isoformat(),
        }
        env_path = EVIDENCE_DIR / (
            f"mint-{batch_id}-{plan['asset'].lower()}-{correlation_id[:8]}.json"
        )
        env_path.write_text(json.dumps(env, indent=2, sort_keys=True))
        env["_sha256"] = hashlib.sha256(env_path.read_bytes()).hexdigest()

    _audit(correlation_id, actor, approval_ref, batch_id, txs, results)
    emit(
        "COMPLETED", correlation_id,
        "mints broadcast and receipt-verified through MonetaryLayerV2",
        mintBatchId=batch_id, transactions=txs, mints=results,
        approvalRef=approval_ref, preflight=preflight,
    )


def _encode_grant(sel, role: bytes, acct: str) -> bytes:
    return (sel("grantRole(bytes32,address)") + role
            + bytes.fromhex(acct.lower().replace("0x", "").rjust(64, "0")))


def _role(name: str) -> bytes:
    from Crypto.Hash import keccak
    h = keccak.new(digest_bits=256); h.update(name.encode())
    return bytes.fromhex(h.hexdigest())


def _balance_of(w3, sel, token: str, wallet: str) -> int:
    data = sel("balanceOf(address)") + bytes.fromhex(
        wallet.lower().replace("0x", "").rjust(64, "0"))
    try:
        r = w3.eth.call({"to": Web3.to_checksum_address(token),
                         "data": "0x" + data.hex()})
        return int.from_bytes(r, "big")
    except Exception:
        return 0


def _token_units(w3, sel, token: str, amount_usd6: int) -> int:
    try:
        r = w3.eth.call({"to": Web3.to_checksum_address(token),
                         "data": "0x" + sel("decimals()").hex()})
        return amount_usd6 * (10 ** (int.from_bytes(r, "big") - 6))
    except Exception:
        return amount_usd6


def _encode_mint(sel, fn: str, to: str, amount_usd6: int, reason: str) -> bytes:
    from web3 import Web3
    head = sel(f"{fn}(address,uint256,string)")
    to_pad = bytes.fromhex(to.lower().replace("0x", "").rjust(64, "0"))
    amt = amount_usd6.to_bytes(32, "big")
    off = (96).to_bytes(32, "big")
    rb = reason.encode()
    rlen = len(rb).to_bytes(32, "big")
    rdata = rb + b"\x00" * ((32 - len(rb) % 32) % 32)
    return head + to_pad + amt + off + rlen + rdata


def _audit(correlation_id, actor, approval_ref, batch_id, txs, results) -> None:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import korenet_mssql
        conn = korenet_mssql.connect()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO exchange.audit_events "
                "(event_type, correlation_id, causation_id, actor, runbook_id, "
                " approval_ref, payload) VALUES (?,?,?,?,?,?,?)",
                ("sovereign.mint.executed", correlation_id, correlation_id,
                 actor, RUNBOOK_ID, approval_ref,
                 json.dumps({"batchId": batch_id, "txs": txs,
                             "mints": results}, default=str)),
            )
            conn.commit()
        conn.close()
    except Exception:
        pass  # audit persistence is best-effort; chain receipts are canonical


if __name__ == "__main__":
    run()

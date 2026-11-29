"""Call Benjii Prime /api/v1/prime/orchestrate with full Q.U.E.S.T. auth.

QUEST contract (services/shared/quest_security.py):
  1. JWT  - HS256, iss=https://auth.korenet.cloud, aud=korenet-fleet, exp+iat required
  2. LICK - x-kore-lick-signature = HMAC_SHA256(key, "{ts}.{nonce}.{sha256hex(body)}")
  3. KoreID - x-kore-id header, KID-TYPE-DOMAIN-YYYYMMDD-16hex

Reads secrets from env: BP_JWT_SECRET, BP_LICK_KEY (never hardcoded).
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone

BASE = os.environ.get("BP_URL", "http://localhost:18080")
JWT_SECRET = os.environ["BP_JWT_SECRET"]
LICK_KEY = os.environ["BP_LICK_KEY"]
AGENT_ID = os.environ.get("BP_AGENT_ID", "benjii-prime")


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def mint_jwt() -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "iat": now,
        "exp": now + 600,
        "sub": AGENT_ID,
        "agent_id": AGENT_ID,
    }
    signing_input = (
        b64u(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + b64u(json.dumps(payload, separators=(",", ":")).encode())
    )
    sig = hmac.new(JWT_SECRET.encode(), signing_input.encode(), hashlib.sha256).digest()
    return signing_input + "." + b64u(sig)


def mint_koreid() -> str:
    # KID-<TYPE>-<DOMAIN>-<YYYYMMDD>-<sha256[:16]> over canonical payload+parent
    t, d, parent = "AGT", "ORCH", "GENESIS-07"
    date = datetime.now(timezone.utc).strftime("%Y%m%d")
    payload = {
        "agent": AGENT_ID,
        "purpose": "m1-liquidity-orchestration",
        "ts": time.time(),
    }
    canon = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode()
    seed = b"\x1f".join([t.encode(), d.encode(), date.encode(), parent.encode(), canon])
    digest = hashlib.sha256(seed).hexdigest()[:16]
    return f"KID-{t}-{d}-{date}-{digest}"


def lick_sign(ts: str, nonce: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    msg = f"{ts}.{nonce}.{body_hash}".encode()
    return hmac.new(LICK_KEY.encode(), msg, hashlib.sha256).hexdigest()


def call(path: str, body: bytes):
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + mint_jwt(),
        "x-kore-agent-id": AGENT_ID,
        "x-kore-lick-timestamp": ts,
        "x-kore-lick-nonce": nonce,
        "x-kore-lick-signature": lick_sign(ts, nonce, body),
        "x-kore-id": mint_koreid(),
    }
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


OBJECTIVE = (
    "Restore visible market value for M1 token (KUSDv2 / KoreStableV2) on "
    "Etherscan and KoreChain"
)

STEPS = [
    {
        "action": "verify KUSDv2 token contract state, totalSupply and MonetaryLayerV2 reserve coverage on Ethereum mainnet and KoreChain chainId 7777",
        "domain": "blockchain",
        "agent": "chain-index-agent",
        "kind": "read",
        "params": {
            "ethereum_kusdv2": "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
            "korechain_kusdv2": "0x7ac4ed71f628501c596eec7fc7cc367bbe2a6df9",
            "monetary_layer_v2_eth": "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3",
            "uniswap_v3_position_nft": "1387303",
        },
    },
    {
        "action": "verify KoreChain block production resumed after liveness transaction 0x51004d7a26232499ba3ac334d1345fb3db8050f87c294b782d372a1897b0f6ad mined in block 274",
        "domain": "blockchain",
        "agent": "chain-index-agent",
        "kind": "read",
        "params": {
            "chain_id": 7777,
            "evidence_tx": "0x51004d7a26232499ba3ac334d1345fb3db8050f87c294b782d372a1897b0f6ad",
            "block": 274,
        },
    },
    {
        "action": "collect evidence pack for M1 liquidity remediation: pool state, position state, chain liveness, multisig balances",
        "domain": "audit",
        "agent": "inspector-gadget",
        "kind": "shadow",
        "params": {"correlation": "M1-LIQUIDITY-2026-11-24"},
    },
    {
        "action": "execute treasury multisig decreaseLiquidity and collect on Uniswap V3 position NFT 1387303 (KUSDv2/USDT fee 500) to recover KUSDv2 inventory",
        "domain": "settlement",
        "agent": "emperor-satoshi",
        "kind": "commit",
        "params": {
            "position_manager": "0xC36442b4a4522E871399CD717aBDD847Ab11FE88",
            "token_id": "1387303",
            "multisig": "0xaf3e5083cec5",
            "chain_id": 1,
        },
    },
    {
        "action": "execute treasury multisig mint of new Uniswap V3 KUSDv2/USDT position at tick range centered on current tick -51 to restore active in-range liquidity and Etherscan price display",
        "domain": "settlement",
        "agent": "emperor-satoshi",
        "kind": "commit",
        "params": {
            "pool": "0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9",
            "fee": 500,
            "target_tick": -51,
            "proposed_range": [-150, 50],
            "multisig": "0xaf3e5083cec5",
            "chain_id": 1,
        },
    },
    {
        "action": "coordinate digital-asset settlement finality and bridge evidence for the KUSDv2 liquidity restructure with Emperor Satoshi",
        "domain": "settlement",
        "agent": "emperor-satoshi",
        "kind": "shadow",
        "params": {"scope": "kusdv2-liquity-restructure-finality"},
    },
    {
        "action": "submit Etherscan token metadata update for KUSDv2 using listing package kusdv2-listing-package-20261021.json once hosted logo URL is reachable",
        "domain": "compliance",
        "agent": "the-scribe",
        "kind": "commit",
        "params": {
            "contract": "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
            "listing_package": "kusdv2-listing-package-20261021.json",
            "logo_url": "https://whitepapers.korenet.cloud/brand/korenation-royal-crest-512.png",
        },
    },
]

body = json.dumps(
    {
        "objective": OBJECTIVE,
        "correlation_id": "M1-LIQUIDITY-2026-11-24",
        "steps": STEPS,
    }
).encode()

status, resp = call("/api/v1/prime/orchestrate", body)
print("HTTP", status)
print(json.dumps(resp, indent=2)[:12000])

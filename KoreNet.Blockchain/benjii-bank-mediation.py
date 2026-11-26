"""Benjii Prime mediation orchestration — bank-channel architecture across
Standard Bank and the other SA/African banks, incl. bank-side nodes and
supernodes. Same Q.U.E.S.T. auth as benjii-orchestrate.py.

Env: BP_JWT_SECRET, BP_LICK_KEY, BP_URL (default https://benjii-prime.korenet.cloud)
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

BASE = os.environ.get("BP_URL", "https://benjii-prime.korenet.cloud")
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
    si = (
        b64u(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + b64u(json.dumps(payload, separators=(",", ":")).encode())
    )
    sig = hmac.new(JWT_SECRET.encode(), si.encode(), hashlib.sha256).digest()
    return si + "." + b64u(sig)


def mint_koreid() -> str:
    t, d, parent = "AGT", "MED", "GENESIS-07"
    date = datetime.now(timezone.utc).strftime("%Y%m%d")
    payload = {
        "agent": AGENT_ID,
        "purpose": "bank-channel-mediation",
        "ts": time.time(),
    }
    canon = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    ).encode()
    seed = b"\x1f".join([t.encode(), d.encode(), date.encode(), parent.encode(), canon])
    return f"KID-{t}-{d}-{date}-{hashlib.sha256(seed).hexdigest()[:16]}"


def lick_sign(ts, nonce, body):
    return hmac.new(
        LICK_KEY.encode(),
        f"{ts}.{nonce}.{hashlib.sha256(body).hexdigest()}".encode(),
        hashlib.sha256,
    ).hexdigest()


def call(path, body):
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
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
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


OBJECTIVE = (
    "MEDIATION: Architect and negotiate a way through for KoreNet bank payment "
    "channels — Standard Bank first (R3M ZAR -> OVEX deposit SN302432487F blocked "
    "at Cloudflare Access / missing QWAC / missing trusted-topology), then the "
    "rest of the SA/African bank mesh (ABSA, FNB, Nedbank, Investec, Capitec, "
    "BankservAfrica PayShap). Convene HardKore Team, Bryan Fury and Benjii Prime "
    "as mediators; engage bank-side nodes and supernodes."
)

STEPS = [
    # --- Mediation trio ---
    {
        "action": "HardKore Team: open a mediated incident bridge for the Standard Bank channel block — consolidate evidence (CF Access 403, missing QWAC, TrustedTopology not provisioned, empty ExpressRoute edge) into a single counterparty-facing brief",
        "domain": "incident",
        "agent": "hardkore-team",
        "kind": "shadow",
        "params": {
            "incident": "SB-CHANNEL-BLOCK-20261125",
            "correlation": "OVEX-R3M-M1",
        },
    },
    {
        "action": "Bryan Fury: produce target architecture for bank-side connectivity — ExpressRoute/VPN edge (rg-korenet-edge-standard-bank-production), WireGuard fallback, mTLS router placement, and per-bank channel matrix for SB/ABSA/FNB/Nedbank/Investec/Capitec/BankservAfrica",
        "domain": "architecture",
        "agent": "bryan-fury",
        "kind": "shadow",
        "params": {
            "edge_rg": "rg-korenet-edge-standard-bank-production",
            "banks": [
                "SBZAZAJJ",
                "ABSAZAJJ",
                "FIRNZAJJ",
                "NEDSZAJJ",
                "IVESZAJJ",
                "CABLZAJJ",
                "LISAZAJJ",
            ],
        },
    },
    {
        "action": "Benjii Prime: arbitrate mediation plan — sequence bank outreach (SB first), assign counterparty asks (QWAC cert / CF Access token / trusted-topology AP number / IP allowlist), and define go-live gates per bank",
        "domain": "orchestration",
        "agent": "benjii-prime",
        "kind": "shadow",
        "params": {"framework": "counterparty-mediation", "priority_bank": "SBZAZAJJ"},
    },
    # --- Bank-side nodes ---
    {
        "action": "standardbank-agent-node (korenet ns): probe and attest bank-side node readiness — RTN evidence endpoints, Service Bus rail-events subscription, pairing manifest; report reachability for mediation channel",
        "domain": "bank-nodes",
        "agent": "bank-agent-node",
        "kind": "read",
        "params": {"node": "agent-standardbank", "bic": "SBZAZAJJ"},
    },
    {
        "action": "Sweep all *-agent-node deployments in korenet ns (absa, fnb, nedbank, investec, capitec, sbsa) for liveness and evidence-ingest health; flag any bank with a dead node before outreach",
        "domain": "bank-nodes",
        "agent": "bank-agent-node",
        "kind": "read",
        "params": {"scope": "sa-bank-mesh"},
    },
    {
        "action": "Dispatch mediation handshake/request package to each bank-agent node via EDGE_INSTRUCTION_BUS / Service Bus rail-events: request bank-side contact confirmation, API entitlement status, and certification/cert issuance status",
        "domain": "bank-nodes",
        "agent": "bank-agent-node",
        "kind": "shadow",
        "params": {
            "channel": "servicebus:rail-events",
            "message": "bank-channel-mediation-request-v1",
        },
    },
    # --- Supernodes ---
    {
        "action": "sa-bank-supernode / corridor supernodes: score and rank bank corridors by channel readiness (SB blocked, FNB payments-live armed, Investec creds revoked, ABSA/Nedbank consent pending) and produce recommended mediation order",
        "domain": "supernodes",
        "agent": "corridor-agent",
        "kind": "read",
        "params": {"config": "config/banking/sa-bank-supernode-wiring.v1.yaml"},
    },
    {
        "action": "Supernode layer: register the mediation request as a fleet-wide objective so every bank supernode picks up its bank-specific ask (cert/creds/allowlist) and reports status upstream",
        "domain": "supernodes",
        "agent": "koremesh",
        "kind": "shadow",
        "params": {"objective": "bank-channel-unblock-2026Q4"},
    },
    # --- Deliverables ---
    {
        "action": "Scribe: consolidate mediation outputs into a counterparty pack per bank (architecture diagram, IP allowlist doc, cert request, endpoint matrix) for owner review before external send",
        "domain": "audit",
        "agent": "the-scribe",
        "kind": "shadow",
        "params": {"deliverable": "bank-mediation-pack-20261125"},
    },
]

body = json.dumps(
    {
        "objective": OBJECTIVE,
        "correlation_id": "BANK-MEDIATION-2026-11-25",
        "steps": STEPS,
    }
).encode()

status, resp = call("/api/v1/prime/orchestrate", body)
print("HTTP", status)
print(json.dumps(resp, indent=2)[:14000])

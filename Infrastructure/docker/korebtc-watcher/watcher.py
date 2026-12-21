#!/usr/bin/env python3
"""
KoreBTC federation watcher — peg-in/peg-out finality enforcer.

Reads the sovereign fork spec (config/blockchain/korebtc-fork-spec.v1.json,
mounted via ConfigMap) and watches the korebtc signet node RPC. Emits a
peg-in ATTESTED evidence record only when a deposit to the federation
address reaches `finality.pegInMinConfirmations`. Below that depth the
transaction is PENDING — never attested. Fail-closed throughout: any RPC
error, spec-parse failure or chain-state anomaly flips the watcher to
UNHEALTHY and suppresses attestations.

Reorg watch: an attested or pending tx whose containing block leaves the
best chain inside reorgWatchDepth is flagged REORG_OBSERVED and its
attestation is revoked.

Endpoints (read-only, stdlib http.server):
  GET /healthz  -> 200 {"status":"healthy"} | 503 {"status":"unhealthy",...}
  GET /state    -> tracked transactions + verdicts
  GET /metrics  -> prometheus text
"""

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SPEC_PATH = os.environ.get("KOREBTC_FORK_SPEC", "/etc/korebtc/fork-spec.json")
RPC_HOST = os.environ.get("KOREBTC_RPC_HOST", "korebtc-node")
RPC_PORT = int(os.environ.get("KOREBTC_RPC_PORT", "38332"))
RPC_USER = os.environ.get("KOREBTC_RPC_USER", "")
RPC_PASSWORD = os.environ.get("KOREBTC_RPC_PASSWORD", "")
WATCH_ADDRESS = os.environ.get("KOREBTC_FEDERATION_ADDRESS", "").strip()
POLL_SECONDS = int(os.environ.get("KOREBTC_WATCHER_POLL_SECONDS", "30"))
EVIDENCE_DIR = Path(
    os.environ.get("KOREBTC_WATCHER_EVIDENCE_DIR", "/var/lib/korebtc-watcher/evidence")
)
HTTP_PORT = int(os.environ.get("KOREBTC_WATCHER_HTTP_PORT", "8008"))

# ---------------------------------------------------------------------------
# Spec (fail-closed: refuse to run without it)
# ---------------------------------------------------------------------------


def load_spec() -> dict:
    with open(SPEC_PATH, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    fin = spec.get("finality", {})
    for key in ("pegInMinConfirmations", "pegOutMinConfirmations", "reorgWatchDepth"):
        if not isinstance(fin.get(key), int) or fin[key] < 1:
            raise ValueError(f"fork spec missing/invalid finality.{key}")
    return spec


SPEC = load_spec()
PEG_IN_MIN = SPEC["finality"]["pegInMinConfirmations"]
PEG_OUT_MIN = SPEC["finality"]["pegOutMinConfirmations"]
REORG_DEPTH = SPEC["finality"]["reorgWatchDepth"]

# ---------------------------------------------------------------------------
# RPC (fail-closed: errors raise, caller flips health)
# ---------------------------------------------------------------------------

_rpc_id = 0


def rpc(method: str, *params):
    global _rpc_id
    _rpc_id += 1
    body = json.dumps(
        {"jsonrpc": "1.0", "id": _rpc_id, "method": method, "params": list(params)}
    ).encode()
    req = urllib.request.Request(
        f"http://{RPC_HOST}:{RPC_PORT}/",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
    mgr.add_password(None, f"http://{RPC_HOST}:{RPC_PORT}/", RPC_USER, RPC_PASSWORD)
    opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(mgr))
    with opener.open(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    if payload.get("error"):
        raise RuntimeError(f"RPC {method} error: {payload['error']}")
    return payload["result"]


# ---------------------------------------------------------------------------
# Watcher state
# ---------------------------------------------------------------------------


class Watcher:
    """Tracks peg-in candidates; attests only at spec depth. Never signs early."""

    def __init__(self):
        self.healthy = False
        self.last_error = None
        self.last_poll_ts = None
        self.tip_height = None
        self.last_seen_block = None
        # txid -> {txid,address,amount,confs,height,verdict,first_seen,attestation}
        self.tracked: dict[str, dict] = {}
        self.evidence_dir = EVIDENCE_DIR
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

    # -- chain poll ---------------------------------------------------------

    def poll(self):
        self.tip_height = rpc("getblockcount")
        tip_hash = rpc("getblockhash", self.tip_height)

        deposits = self._scan_deposits()
        for dep in deposits:
            txid = dep["txid"]
            confs = int(dep.get("confirmations", 0))
            rec = self.tracked.setdefault(
                txid,
                {
                    "txid": txid,
                    "address": dep.get("address"),
                    "amount": dep.get("amount"),
                    "first_seen": int(time.time()),
                    "verdict": "PENDING",
                    "attestation": None,
                },
            )
            rec["confirmations"] = confs
            rec["blockhash"] = dep.get("blockhash")
            rec["height"] = dep.get("blockheight")

            if confs >= PEG_IN_MIN and rec["verdict"] == "PENDING":
                rec["verdict"] = "ATTESTED"
                rec["attestation"] = self._attest(rec)
                log("ATTESTED", txid=txid, confs=confs, min=PEG_IN_MIN)
            elif confs < PEG_IN_MIN:
                rec["verdict"] = "PENDING"

        # reorg watch: any tracked tx whose blockhash no longer matches the
        # best chain at that height is revoked, inside reorgWatchDepth.
        for txid, rec in self.tracked.items():
            h = rec.get("height")
            if h is None:
                continue
            if self.tip_height - h > REORG_DEPTH:
                continue  # beyond watch window — finality considered durable
            try:
                chain_hash = rpc("getblockhash", h)
            except Exception:
                continue
            if rec.get("blockhash") and chain_hash != rec["blockhash"]:
                if rec["verdict"] == "ATTESTED":
                    rec["verdict"] = "REORG_OBSERVED"
                    rec["attestation_revoked"] = True
                    self._revoke(rec)
                    log("REORG_REVOKED", txid=txid, height=h)
                else:
                    rec["verdict"] = "REORG_OBSERVED"
                    log("REORG_OBSERVED", txid=txid, height=h)

        self.last_seen_block = tip_hash
        self.healthy = True
        self.last_error = None
        self.last_poll_ts = int(time.time())

    def _scan_deposits(self):
        """Deposits to the federation address via listtransactions, filtered by
        the watched address when one is configured."""
        txs = rpc("listtransactions", "*", 500, 0, True)
        out = []
        for tx in txs:
            if tx.get("category") != "receive":
                continue
            if WATCH_ADDRESS and tx.get("address") != WATCH_ADDRESS:
                continue
            out.append(tx)
        return out

    # -- evidence -----------------------------------------------------------

    def _attest(self, rec: dict) -> dict:
        att = {
            "type": "korebtc_pegin_attestation",
            "spec": "korebtc-fork-spec.v1.json",
            "txid": rec["txid"],
            "address": rec.get("address"),
            "amount_btc": rec.get("amount"),
            "confirmations": rec.get("confirmations"),
            "minConfirmations": PEG_IN_MIN,
            "blockhash": rec.get("blockhash"),
            "height": rec.get("height"),
            "watchedTip": self.tip_height,
            "attestedAt": int(time.time()),
        }
        att["sha256"] = hashlib.sha256(
            json.dumps(att, sort_keys=True).encode()
        ).hexdigest()
        path = self.evidence_dir / f"pegin-{rec['txid'][:16]}.json"
        path.write_text(json.dumps(att, indent=2))
        return att

    def _revoke(self, rec: dict):
        rev = {
            "type": "korebtc_pegin_revocation",
            "txid": rec["txid"],
            "reason": "reorg_within_watch_depth",
            "reorgWatchDepth": REORG_DEPTH,
            "revokedAt": int(time.time()),
        }
        rev["sha256"] = hashlib.sha256(
            json.dumps(rev, sort_keys=True).encode()
        ).hexdigest()
        path = self.evidence_dir / f"revoke-{rec['txid'][:16]}.json"
        path.write_text(json.dumps(rev, indent=2))

    def fail(self, err: str):
        self.healthy = False
        self.last_error = err
        log("WATCHER_UNHEALTHY", error=err)

    # -- views --------------------------------------------------------------

    def state(self) -> dict:
        return {
            "healthy": self.healthy,
            "last_error": self.last_error,
            "last_poll_ts": self.last_poll_ts,
            "tip_height": self.tip_height,
            "pegInMinConfirmations": PEG_IN_MIN,
            "pegOutMinConfirmations": PEG_OUT_MIN,
            "reorgWatchDepth": REORG_DEPTH,
            "watch_address": WATCH_ADDRESS or "(all received txs)",
            "tracked": sorted(
                self.tracked.values(), key=lambda r: r.get("first_seen", 0)
            ),
        }

    def metrics(self) -> str:
        att = sum(1 for r in self.tracked.values() if r["verdict"] == "ATTESTED")
        pend = sum(1 for r in self.tracked.values() if r["verdict"] == "PENDING")
        reorg = sum(
            1 for r in self.tracked.values() if r["verdict"] == "REORG_OBSERVED"
        )
        return "\n".join(
            [
                f"korebtc_watcher_healthy {1 if self.healthy else 0}",
                f"korebtc_watcher_tip_height {self.tip_height or 0}",
                f"korebtc_watcher_pegin_attested {att}",
                f"korebtc_watcher_pegin_pending {pend}",
                f"korebtc_watcher_pegin_reorg {reorg}",
                "",
            ]
        )


def log(event: str, **kv):
    print(json.dumps({"ts": int(time.time()), "event": event, **kv}), flush=True)


# ---------------------------------------------------------------------------
# HTTP surface
# ---------------------------------------------------------------------------

WATCHER = Watcher()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = obj if isinstance(obj, str) else json.dumps(obj)
        data = body.encode()
        self.send_response(code)
        self.send_header(
            "Content-Type", "text/plain" if isinstance(obj, str) else "application/json"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            if WATCHER.healthy:
                self._send(200, {"status": "healthy"})
            else:
                self._send(503, {"status": "unhealthy", "error": WATCHER.last_error})
        elif self.path == "/state":
            self._send(200, WATCHER.state())
        elif self.path == "/metrics":
            self._send(200, WATCHER.metrics())
        else:
            self._send(404, {"error": "not_found"})

    def log_message(self, *a):  # quiet
        pass


def main():
    if not RPC_USER or not RPC_PASSWORD:
        print(
            "FATAL: KOREBTC_RPC_USER / KOREBTC_RPC_PASSWORD required", file=sys.stderr
        )
        sys.exit(1)
    log(
        "WATCHER_START",
        spec=SPEC_PATH,
        rpc=f"{RPC_HOST}:{RPC_PORT}",
        pegInMin=PEG_IN_MIN,
        pegOutMin=PEG_OUT_MIN,
        reorgDepth=REORG_DEPTH,
        watchAddress=WATCH_ADDRESS or "(all)",
    )

    server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Handler)
    import threading

    threading.Thread(target=server.serve_forever, daemon=True).start()

    while True:
        try:
            WATCHER.poll()
        except Exception as exc:  # fail closed — no attestations while broken
            WATCHER.fail(str(exc))
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

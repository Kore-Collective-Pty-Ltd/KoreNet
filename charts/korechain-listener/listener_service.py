#!/usr/bin/env python3
"""
KoreChain Listener Service — production LockMint bridge relayer host.

NOT a health-only stub. On startup this constructs the real ``LockMintRelayer``
(korenet_infrastructure/bridges/lockmint_relayer.py) from the environment and
drives its ``tick()`` polling loop in a background thread: it watches
``EscrowVault.Locked`` on the source chain and ``LockMintBridge.BurnForUnlock``
on the destination chain, and submits ``mintFromLock`` / ``releaseFromBurn``
with M-of-N federation signatures.

Fail-closed and honest: if the relayer cannot be constructed (missing RPC,
contract addresses, submitter key, or federation keys) or no poll cycle has
succeeded within ``KORE_RELAYER_READY_STALE_S`` seconds, readiness reports 503.
A ready pod therefore always means a live, polling relayer — never a stub.

Required environment (relayer fails closed without these):
  KORE_RELAYER_SOURCE_RPC, KORE_RELAYER_DEST_RPC,
  KORE_RELAYER_VAULT_ADDRESS, KORE_RELAYER_BRIDGE_ADDRESS,
  KORE_RELAYER_SUBMITTER_KEY, KORE_RELAYER_FEDERATION_KEYS
Optional:
  KORE_RELAYER_POLL_INTERVAL_S (default 3), KORE_RELAYER_CONFIRMATIONS,
  KORE_RELAYER_MAX_BLOCKS_PER_TICK, KORE_RELAYER_READY_STALE_S (default 60),
  PORT (default 80), LOG_LEVEL (default INFO)
"""
import logging
import os
import threading
import time
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from security import FleetSecurity, install_fleet_security
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger("korechain-listener")

app = FastAPI(title="KoreChain Listener Service", version="7.7.7")


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    response.headers.setdefault(
        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
    )
    return response


install_fleet_security(app, FleetSecurity("korechain-listener", "KORECHAIN_LISTENER"))

_READY_STALE_S = float(os.getenv("KORE_RELAYER_READY_STALE_S", "60"))
_POLL_S = float(os.getenv("KORE_RELAYER_POLL_INTERVAL_S", "3"))

_state_lock = threading.Lock()
_state: Dict[str, Any] = {
    "relayer_constructed": False,
    "construct_error": None,
    "tick_count": 0,
    "last_tick_ts": 0.0,
    "last_tick_ok_ts": 0.0,
    "last_error": None,
    "relays_executed": 0,
    "started_ts": time.time(),
}
_stop = threading.Event()
_relayer = None


def _load_relayer_class():
    # Import lazily so missing web3 / eth-account / relayer deps surface as a
    # not-ready state instead of crash-looping the whole web server.
    try:
        from lockmint_relayer import LockMintRelayer  # flat copy inside image

        return LockMintRelayer
    except ImportError:
        from korenet_infrastructure.bridges.lockmint_relayer import LockMintRelayer

        return LockMintRelayer


def _relayer_loop() -> None:
    global _relayer
    # Phase 1: construct (retry — the source/dest RPC may not be reachable yet).
    while not _stop.is_set():
        try:
            relayer_cls = _load_relayer_class()
            _relayer = relayer_cls.from_environment()
            with _state_lock:
                _state["relayer_constructed"] = True
                _state["construct_error"] = None
            logger.info(
                "LockMintRelayer constructed from environment; entering poll loop"
            )
            break
        except Exception as exc:  # RelayerError, missing deps, RPC connectivity
            with _state_lock:
                _state["relayer_constructed"] = False
                _state["construct_error"] = str(exc)
            logger.error("LockMintRelayer construction failed (fail-closed): %s", exc)
            _stop.wait(min(30.0, max(5.0, _POLL_S)))
    # Phase 2: poll loop — one real relayer tick per iteration.
    while not _stop.is_set() and _relayer is not None:
        t0 = time.time()
        try:
            results = _relayer.tick()
            relayed = (
                sum(len(v) for v in results.values())
                if isinstance(results, dict)
                else 0
            )
            with _state_lock:
                _state["tick_count"] += 1
                _state["last_tick_ts"] = t0
                _state["last_tick_ok_ts"] = t0
                _state["last_error"] = None
                _state["relays_executed"] += relayed
            if relayed:
                logger.info("relayer tick relayed %d bridge event(s)", relayed)
        except Exception as exc:
            with _state_lock:
                _state["tick_count"] += 1
                _state["last_tick_ts"] = t0
                _state["last_error"] = str(exc)
            logger.error("relayer tick error (retry next poll): %s", exc)
        _stop.wait(_POLL_S)


@app.on_event("startup")
async def _startup() -> None:
    threading.Thread(target=_relayer_loop, name="lockmint-relayer", daemon=True).start()


@app.on_event("shutdown")
async def _shutdown() -> None:
    _stop.set()


def _ready() -> bool:
    with _state_lock:
        if not _state["relayer_constructed"]:
            return False
        last_ok = _state["last_tick_ok_ts"]
    return last_ok > 0 and (time.time() - last_ok) <= _READY_STALE_S


def _snapshot() -> Dict[str, Any]:
    with _state_lock:
        snap = dict(_state)
    snap["ready"] = _ready()
    snap["ready_stale_s"] = _READY_STALE_S
    snap["now"] = time.time()
    return snap


@app.get("/healthz")
async def liveness():
    # Liveness: the process is serving. Independent of relayer readiness so k8s
    # does not kill the pod while the relayer retries an unreachable RPC.
    return {"status": "alive", "service": "korechain-listener", "version": "7.7.7"}


@app.get("/ready")
async def readiness():
    snap = _snapshot()
    return JSONResponse(status_code=200 if snap["ready"] else 503, content=snap)


@app.get("/health")
async def health():
    snap = _snapshot()
    snap["service"] = "korechain-listener"
    snap["status"] = "healthy" if snap["ready"] else "unhealthy"
    return JSONResponse(status_code=200 if snap["ready"] else 503, content=snap)


@app.get("/status")
async def status():
    return _snapshot()


@app.get("/")
async def root():
    return {
        "message": "KoreChain Listener Service (LockMint relayer host)",
        "version": "7.7.7",
    }


if __name__ == "__main__":
    port = int(os.getenv("PORT", "80"))
    logger.info("Starting KoreChain Listener Service (relayer host) on port %d", port)
    run(app, host="0.0.0.0", port=port)
